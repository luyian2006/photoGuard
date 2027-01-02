"""报告 4.4.1 和表 7 的合成图验证。无需加载检测模型。"""
import io
import json
from pathlib import Path
import sys
import time

import cv2
from fastapi import HTTPException
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "PhotoGuard"))
from C import vision


def reject(code, *args):
    try:
        vision.render(*args)
    except HTTPException as exc:
        assert exc.status_code == code, (code, exc.status_code)
        return
    raise AssertionError(f"预期拒绝请求，状态码 {code}")


def check_export(image):
    raw = cv2.imencode(".png", image)[1].tobytes()
    boxes = [["M1", 50, 50, 170, 130], ["M2", 120, 90, 240, 170]]
    manual = json.dumps(boxes)
    for selected in (["M1"], ["M2"], ["M1", "M2"]):
        mask = np.zeros(image.shape[:2], bool)
        for key, x, y, right, bottom in boxes:
            if key in selected:
                mask[y:bottom, x:right] = True
        assert mask.sum() == (9600 if len(selected) == 1 else 17200)
        for method in ("solid", "mosaic", "blur"):
            png = vision.render(raw, None, selected, method, 60, manual)
            result = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
            assert result.shape == image.shape
            assert np.array_equal(image[~mask], result[~mask])
            assert np.any(image[mask] != result[mask])
            if method == "solid":
                assert not result[mask].any()
        print(selected, mask.sum(), "像素，三种方法通过")

    reject(422, raw, None, ["M1"], "solid", 60, '[["M1",-1,0,70,80]]')
    reject(422, raw, None, ["M3"], "solid", 60, manual)
    reject(409, raw, "missing", ["M1"], "solid", 60, manual)
    vision._records["mismatch"] = (time.monotonic()+60, b"wrong", [], None)
    try:
        reject(409, raw, "mismatch", ["M1"], "solid", 60, manual)
    finally:
        vision._records.pop("mismatch", None)


def check_geometry(image):
    for orientation, turns in [(1, 0), (3, 2), (6, 3), (8, 1)]:
        buffer = io.BytesIO()
        source = Image.fromarray(image)
        exif = source.getexif()
        exif[274] = orientation
        source.save(buffer, format="PNG", exif=exif)
        expected = np.rot90(image[:, :, ::-1], turns)
        assert np.array_equal(vision.decode(buffer.getvalue()), expected)

    for w, h in [(3420, 2280), (2280, 3420), (3001, 2103), (1440, 950), (1000, 720)]:
        scale = min(1, 1440 / max(w, h))
        pw, ph = round(w * scale), round(h * scale)
        boxes = [[0, 0, pw, ph], [0, 0, 1, 1], [pw-1, ph-1, pw, ph], [37, 13, 52, 31]]
        for box in boxes:
            result = vision.restore_regions([{"bbox": box}], (ph, pw), w, h)[0]["bbox"]
            for i, (actual, coord) in enumerate(zip(result, box)):
                target = coord * (w / pw if i % 2 == 0 else h / ph)
                error = target - actual if i < 2 else actual - target
                assert -1e-8 <= error < 1, (box, result)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("请勿使用 -O 或 -OO 关闭断言")
    image = np.random.default_rng(2006).integers(1, 256, (480, 640, 3), dtype=np.uint8)
    check_export(image)
    check_geometry(image)
    print("通过：9 组导出、4 种异常、4 种 EXIF 方向、20 个坐标框。")
