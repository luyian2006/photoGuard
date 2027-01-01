"""C adapter for A. Keep only the digest and full regions, never image pixels."""
import hashlib
import json
import os
import secrets
import struct
import sys
import time
from functools import partial
from io import BytesIO
from pathlib import Path
from threading import Lock
from concurrent.futures import ThreadPoolExecutor

from fastapi import HTTPException
from PIL import Image, ImageOps
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# B is optional at runtime. Keep its adapter isolated from A and only load
# PaddleOCR lazily when local B model files are available.
B_ROOT = ROOT / "B"
if B_ROOT.is_dir():
    sys.path.insert(0, str(B_ROOT))
from A.algorithms.inference_limits import bounded_image
from A.algorithms.image_io import read_image
import cv2
from A.algorithms.masks import build_mask, region_mask
from A.algorithms.model_config import model_path
from A.algorithms.redaction import redact
from A.algorithms.regions import assign_ids

try:
    from photoguard_b.c_adapter import to_c_display as _b_to_c_display
    from photoguard_b.runtime import configured_service
except ImportError:
    _b_to_c_display = None
    configured_service = None

if __package__:
    from .text_bridge import create_service, recognition_acceleration_enabled
    from .text_geometry import oriented_text_corners, text_polygon_mask
else:
    from text_bridge import create_service, recognition_acceleration_enabled
    from text_geometry import oriented_text_corners, text_polygon_mask

EXAMPLES = ROOT / "A" / "examples"
NAMES = {"mixed", "face", "qr", "multi_small_edge_occluded", "blank", "exif"}
_records = {}
_lock = Lock()
_inference = Lock()
_text_lock = Lock()
_text_detector = None


def _expire_records():
    # Called under _lock. Records are inserted in expiration order.
    now = time.monotonic()
    while _records:
        oldest = next(iter(_records))
        if _records[oldest][0] > now:
            break
        del _records[oldest]


def discard(token):
    with _lock:
        _records.pop(token, None)


def sweep():
    with _lock:
        _expire_records()


def text_candidates(raw, width, height):
    display = _b_to_c_display(raw, width, height)["detections"]
    return _join_text(raw, display)


def _join_text(raw, display, size=None):
    by_id = {r["id"]: r for r in raw}
    # A merged digit grid can cover multiple OCR rows or have no OCR ID.
    texts = []
    for item in display:
        row = by_id.get(item["id"])
        text = {**(row or {}), **item}
        text.pop("corners", None)
        if (size and row and row["text"] == item["text"]
                and os.getenv("PHOTOGUARD_B_PROFILE", "049D") in {"045D", "049D"}):
            corners = oriented_text_corners(row, item, size)
            if corners:
                text["corners"] = corners
        texts.append(text)
    return texts


def ocr_backend():
    return getattr(_text_detector, "backend", "pending")


def close_text():
    global _text_detector
    with _text_lock:
        if hasattr(_text_detector, "close"):
            _text_detector.close()
        _text_detector = None


def _detect_text(original):
    global _text_detector
    if configured_service is None:
        return [], "unavailable", None
    try:
        with _text_lock:
            if _text_detector is None:
                _text_detector = create_service(B_ROOT, partial(configured_service, with_strength=True))
            result = _text_detector.detect_bgr(original)
        raw = result["regions"]
        h, w = original.shape[:2]
        if result["display"]["image"] != {"width": w, "height": h}:
            return [], "failed", None
        texts = _join_text(raw, result["display"]["detections"], (w, h))
        raw_boxes = {row["id"]: row.get("_core") for row in raw}
        for text in texts:
            text["_ocr_box"] = raw_boxes.get(text["id"])
        status = "ready" if texts else "ordinary" if result.get("has_text", raw) else "no_text"
        return texts, status, result.get("text_strength")
    except (ImportError, FileNotFoundError):
        return [], "unavailable", None
    except Exception:
        # Isolate optional OCR failures without logging recognized text.
        return [], "failed", None


def example_path(name):
    if name not in NAMES:
        raise HTTPException(404, "样例不存在。")
    return EXAMPLES / (name + (".jpg" if name == "exif" else ".png"))


# Only OCR uses this limit. A controls its own tiles in original coordinates.
MAX_DETECT_EDGE = 1440


def decode(body):
    try:
        with Image.open(BytesIO(body), formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.format == "WEBP" and image.is_animated:
                raise HTTPException(400, "暂不支持动态 WebP，请选择静态图片。")
            if image.width * image.height > 24_000_000:
                raise HTTPException(413, "图片超过 2400 万像素，请缩小后重试。")
            ImageOps.exif_transpose(image, in_place=True)
            rgb = image if image.mode == "RGB" else image.convert("RGB")
            pixels = np.frombuffer(rgb.tobytes("raw", "BGR"), dtype=np.uint8)
            return pixels.reshape(rgb.height, rgb.width, 3)
    except (Image.DecompressionBombError, OSError, ValueError, SyntaxError, OverflowError, struct.error) as exc:
        raise HTTPException(400, "无法读取 JPG、PNG 或 WebP 图片。") from exc


def restore_regions(rows, shape, width, height):
    h, w = shape[:2]
    if (w, h) == (width, height):
        return rows
    restored = []
    for row in rows:
        l, t, r, b = row["bbox"]
        # Round outwards to retain the complete half-open box.
        box = [l * width // w, t * height // h,
               (r * width + w - 1) // w, (b * height + h - 1) // h]
        item = {**row, "bbox": box}
        if row.get("corners"):
            item["corners"] = [[x * width / w, y * height / h] for x, y in row["corners"]]
        restored.append(item)
    return restored


# Model initialization can change global OpenCV settings. Only parallelize
# after one complete, serialized visual pass. OCR has its own child process.
_visual_ready = False
_PARALLEL_LIMIT = 16_000_000


def infer(original):
    global _visual_ready
    try:
        yunet = model_path("yunet")
        model_path("scrfd")
        model_path("qr")
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "A 模型缺失或校验失败，请检查本地模型。") from exc
    try:
        from A.algorithms.face_detector import detect_faces
        from A.algorithms.qr_detector import detect_qr_codes
        from A.algorithms.rotation import inverse_bbox  # Require A's rotation-capable API.
        # A reuses cached detector instances.
        with _inference:
            rotations = (0, 90, 180, 270)
            if (_visual_ready and os.getenv("PHOTOGUARD_FAST_LOCAL") == "1"
                    and original.shape[0] * original.shape[1] <= _PARALLEL_LIMIT):
                from A.algorithms.cpu_runtime import configure_opencv
                configure_opencv()
                with ThreadPoolExecutor(max_workers=1) as pool:
                    worker = pool.submit(detect_faces, original, yunet, rotations=rotations)
                    qr_rows = detect_qr_codes(original)
                    face_rows = worker.result()
            else:
                face_rows = detect_faces(original, yunet, rotations=rotations)
                qr_rows = detect_qr_codes(original)
                _visual_ready = True
            faces = assign_ids(face_rows, "F")
            codes = assign_ids(qr_rows, "Q")
        return faces + codes
    except ImportError as exc:
        raise HTTPException(503, "请检查 A 模块版本（需支持旋转检测）和推理依赖。") from exc
    except Exception as exc:
        # ONNX Runtime exposes native failures outside Python's RuntimeError tree.
        if not isinstance(exc, (OSError, ValueError, RuntimeError, cv2.error)) and not (
            type(exc).__module__.startswith("onnxruntime.")
        ):
            raise
        raise HTTPException(503, "A 检测失败，请检查本地模型和运行环境。") from exc


def separate_padding(texts, regions, preview_shape, width, height):
    """Only trim display padding that would obstruct a separate visual selection."""
    ph, pw = preview_shape[:2]
    for text in texts:
        raw = text.pop("_ocr_box", None)
        if not raw or text.get("corners"):
            continue
        x, y, r, b = raw
        core = (x * width // pw, y * height // ph,
                (r * width + pw - 1) // pw, (b * height + ph - 1) // ph)
        left, top, right, bottom = text["bbox"]
        if not (left <= core[0] and top <= core[1] and right >= core[2] and bottom >= core[3]):
            continue  # Preserve verified inline substrings.
        for region in regions:
            l, t, u, v = region["bbox"]
            if right <= l or bottom <= t or left >= u or top >= v:
                continue
            # QR polygon rasterization can include the last edge pixel.
            if u < core[0]:
                left = max(left, int(u) + 1)
            elif v < core[1]:
                top = max(top, int(v) + 1)
            elif l >= core[2]:
                right = min(right, int(l))
            elif t >= core[3]:
                bottom = min(bottom, int(t))
        text["bbox"] = [left, top, right, bottom]


def _parallel_analysis(original, preview):
    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(_detect_text, preview)
        regions = infer(original)
        texts, status, strength = job.result()
    return regions, texts, status, strength


def warm_local():
    # Never create a user token or retain any samples during warmup.
    import logging
    log = logging.getLogger("uvicorn.error")
    try:
        sample = np.full((256, 512, 3), 255, dtype=np.uint8)
        cv2.putText(sample, "demo@example.com", (18, 130), cv2.FONT_HERSHEY_SIMPLEX,
                    1.3, (0, 0, 0), 2)
        if os.getenv("PHOTOGUARD_B_PYTHON"):
            _, _, status, _ = _parallel_analysis(sample, sample)
        else:
            infer(sample)
            _, status, _ = _detect_text(sample)
        log.info("PhotoGuard warmup complete (OCR: %s)", status)
    except Exception:
        log.warning("PhotoGuard warmup failed; retrying on next upload.")


def detect(body, example=None, *, scope="all", with_status=False, with_strength=False):
    status = "skipped"
    text_strength = None
    original = decode(body)
    height, width = original.shape[:2]
    if example is None and scope == "visual":
        regions = infer(original)
    elif example is None:
        # Keep large inputs sequential to release the original before OCR.
        if (scope == "all" and os.getenv("PHOTOGUARD_FAST_LOCAL") == "1"
                and os.getenv("PHOTOGUARD_B_PYTHON")
                and width * height <= _PARALLEL_LIMIT):
            preview = bounded_image(original, MAX_DETECT_EDGE)
            regions, texts, status, text_strength = _parallel_analysis(original, preview)
            del original
        else:
            regions = [] if scope == "text" else infer(original)
            preview = bounded_image(original, MAX_DETECT_EDGE)
            del original
            texts, status, text_strength = _detect_text(preview)
        texts = restore_regions(texts, preview.shape, width, height)
        separate_padding(texts, regions, preview.shape, width, height)
        regions = regions + texts
    else:
        if body != example_path(example).read_bytes():
            raise HTTPException(409, "样例与图片不一致。")
        record = json.loads((EXAMPLES / "expected" / example / "run.json").read_text("utf-8"))
        if (width, height) != (record["image"]["width"], record["image"]["height"]):
            raise HTTPException(409, "样例坐标与图片不一致。")
        regions = record["regions"]
    token = secrets.token_urlsafe(24)
    digest = hashlib.sha256(body).digest()
    with _lock:
        _expire_records()
        if len(_records) >= 64:
            _records.pop(next(iter(_records)))
        _records[token] = (time.monotonic() + 900, digest, regions, text_strength)
    result = token, {"width": width, "height": height}, regions
    if with_status:
        result = (*result, status)
    return (*result, text_strength) if with_strength else result


def manual_regions(raw, shape):
    if raw is None:
        return {}
    try:
        if len(raw) > 8192:
            raise ValueError
        rows = json.loads(raw)
        if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
            raise ValueError
        boxes = {}
        for row in rows:
            if not isinstance(row, list) or len(row) != 5:
                raise ValueError
            key, x, y, right, bottom = row
            if (not isinstance(key, str) or not key.startswith("M") or not key.isascii()
                    or not key[1:].isdigit() or key in boxes
                    or not all(type(v) is int for v in row[1:])
                    or not (0 <= x < right <= shape[1] and 0 <= y < bottom <= shape[0])):
                raise ValueError
            boxes[key] = (slice(y, bottom), slice(x, right))
        return boxes
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "手动区域无效，请重新框选。") from exc


def selection_mask(shape, regions, auto, boxes, selected, polygons=None):
    """Selected pixels win. Only the extra face/QR margin yields to unchecked areas."""
    polygons = polygons or {}
    selected = set(selected)
    if auto:
        chosen = [r for r in regions if r["id"] in auto]
        mask = build_mask(shape, chosen, auto, expand=4)
        if len(chosen) < len(regions) or boxes.keys() - selected or polygons.keys() - selected:
            for region in regions:
                if region["id"] not in auto:
                    mask[region_mask(shape, region) != 0] = 0
            for key, area in boxes.items():
                if key not in selected:
                    mask[area] = 0
            for key, points in polygons.items():
                if key not in selected:
                    mask[text_polygon_mask(shape, points) != 0] = 0
            # Restore selected cores after clipping the margin, including intersections.
            for region in chosen:
                cv2.bitwise_or(mask, region_mask(shape, region), dst=mask)
    else:
        mask = np.zeros(shape[:2], dtype=np.uint8)
    for key, area in boxes.items():
        if key in selected:
            mask[area] = 255
    for key, points in polygons.items():
        if key in selected:
            cv2.bitwise_or(mask, text_polygon_mask(shape, points), dst=mask)
    return mask


def render(body, token, selected, method, strength, manual=None, text_level=None):
    with _lock:
        _expire_records()
        record = _records.get(token)
    if token is None and manual is None:
        raise HTTPException(422, "请先检测或手动框选。")
    if token is not None and (not record or time.monotonic() >= record[0]
                              or hashlib.sha256(body).digest() != record[1]):
        raise HTTPException(409, "图片已变更或检测已过期，请重新检测或重新打开样例。")
    regions = record[2] if record else []
    if text_level is not None:
        catalog = record[3] if record else None
        visible = set()
        for level in catalog["levels"] if catalog else ():
            visible.update(level["addedIds"])
            if level["id"] == text_level:
                break
        else:
            raise HTTPException(422, "请选择当前图片的文字隐私强度。")
        regions = [region for region in regions if region["category"] != "text" or region["id"] in visible]
    original = decode(body)
    boxes = manual_regions(manual, original.shape)
    polygons = {}
    # Match displayed text geometry without A's face/QR expansion.
    for region in regions:
        if region["category"] == "text":
            if region.get("corners"):
                polygons[region["id"]] = region["corners"]
                continue
            x, y, right, bottom = region["bbox"]
            boxes[region["id"]] = (slice(y, bottom), slice(x, right))
    regions = [r for r in regions if r["category"] != "text"]
    auto = set(selected) - boxes.keys() - polygons.keys()
    if not selected or auto - {r["id"] for r in regions}:
        raise HTTPException(422, "请选择当前图片的有效区域。")
    mask = selection_mask(original.shape, regions, auto, boxes, selected, polygons)
    result = redact(original, mask, method, strength)
    del original, mask
    ok, png = cv2.imencode(".png", result)
    if not ok:
        raise HTTPException(500, "PNG 编码失败。")
    return png.tobytes()
