"""Inspect the saved OpenCV traces or manually replay a bounded diagnostic sample."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image

from evaluate import from_corners, match, read_image
from prepare import DATASETS, HERE, PREPARED, PROJECT, digest, require


DEFAULT_COMPARISON = HERE / "comparisons/zvz_v8n_vs_opencv_01/predictions.json"
SAMPLES = ("Special_0001.jpg", "Special_0005.tif", "Special_0042.tiff", "Special_0022.tif",
           "Special_0224.jpg", "Special_0002.tif", "Special_0004.tif")
STAGES = ("full_image_count", "local_raw_count", "final_count", "duplicates_removed")
sys.path.insert(0, str(PROJECT))
from algorithms import qr_detector


def audit_cached(rows, index):
    results = {}
    for positive in (True, False):
        group = [r for r in rows if bool(r["targets"]) == positive]
        stats = Counter()
        windows = Counter()
        for row in group:
            info = index[row["id"]]
            cv = row["methods"]["opencv"]
            diag = cv["diagnostics"]
            boxes = qr_detector.generate_windows(info["width"], info["height"])
            require(len(boxes) == diag["window_count"], f"Changed window plan for {row['id']}")
            require(diag["full_image_count"] + diag["local_raw_count"]
                    == diag["final_count"] + diag["duplicates_removed"], f"Invalid stage totals for {row['id']}")
            windows[len(boxes)] += 1
            for k in STAGES:
                stats[k] += diag[k]
            stats["recorded_predictions"] += len(cv["predictions"])
            stats["recorded_matches"] += sum(p["match"] is not None for p in cv["matches"])
            stats["adapter_drops"] += diag["final_count"] - len(cv["predictions"])
            for target in row["targets"]:
                x0, y0, x1, y1 = target["xyxy"]
                stats["qr_gt"] += 1
                stats["gt_fully_inside_a_local_window"] += any(
                    a <= x0 and b <= y0 and x1 <= c and y1 <= d for a, b, c, d in boxes
                )
        results["positive" if positive else "negative"] = {
            "images": len(group), "window_count_histogram": dict(sorted(windows.items())),
            "local_windows": sum(n * total for n, total in windows.items()),
            "stages": dict(stats), "raw_flag_and_raw_quads_saved": False,
        }
    return results


def inspect_image(row, info):
    stored = read_image(info)
    w, h = info["width"], info["height"]
    original = DATASETS / info["source"]
    require(digest(original) == info["source_file_sha256"], f"Original SHA-256 changed: {original}")
    with Image.open(original) as image:
        orientation = image.getexif().get(274, 1)
        rgb = image.convert("RGB")
        require(rgb.size == (w, h) and orientation == 1, f"Unexpected input geometry: {original}")
    flipped = stored[:, :, ::-1]
    fingerprint = sha256(f"{w},{h}:".encode() + flipped.tobytes()).hexdigest()
    require(fingerprint == info["pixel_sha256"] and np.array_equal(flipped, np.asarray(rgb)),
            f"Evaluation decode disagrees with original RGB pixels: {original}")
    return stored, {
        "id": row["id"], "source": row["source"], "size": [w, h], "dtype": str(stored.dtype),
        "exif_orientation": orientation, "rgb_pixel_sha256": fingerprint, "original_rgb_equals_bgr_reordered": True,
        "targets": row["targets"], "cached_opencv": row["methods"]["opencv"]["diagnostics"],
        "cached_opencv_boxes": len(row["methods"]["opencv"]["predictions"]),
    }


def quad_gate(local, window, source):
    """Classify the same rejection gates as the current production _locate."""
    if not np.isfinite(local).all():
        return "nonfinite"
    x0, y0, x1, y1 = window
    if source == "local_crop" and ((local < 0).any() or (local[:, 0] >= x1-x0).any()
                                    or (local[:, 1] >= y1-y0).any()):
        return "local_boundary"
    corners = local + np.array([x0, y0], dtype=np.float32)
    if abs(cv2.contourArea(corners)) <= 1:
        return "area_at_most_one"
    if not cv2.isContourConvex(corners):
        return "nonconvex"
    return "accepted_by_locate"


def trace_native(image, targets):
    factory = qr_detector.cv2.QRCodeDetector
    locate = qr_detector._locate
    calls = []

    class DetectorObserver:
        def __init__(self):
            self.detector = factory()

        def detectMulti(self, pixels):
            found, points = self.detector.detectMulti(pixels)
            entry = calls[-1]
            quads = [] if points is None else np.asarray(points).reshape(-1, 4, 2)
            entry["found"] = bool(found)
            entry["points_is_none"] = points is None
            entry["raw_quad_count"] = len(quads)
            entry["raw_quads"] = [
                {"local_xy": [[float(v) if np.isfinite(v) else None for v in p] for p in quad],
                 "gate": quad_gate(quad, entry["window"], entry["source"]) if found else "found_false"}
                for quad in quads
            ]
            return found, points

    def observe_locate(pixels, window, source, width, height):
        entry = {"source": source, "window": list(window), "input_shape": list(pixels.shape)}
        calls.append(entry)
        regions = locate(pixels, window, source, width, height)
        entry["located"] = regions
        require(sum(q["gate"] == "accepted_by_locate" for q in entry["raw_quads"]) == len(regions),
                "Recorded gate categories disagree with the formal detector output")
        return regions

    actual = {}
    with (
        patch.object(qr_detector, "_locate", side_effect=observe_locate),
        patch.object(qr_detector.cv2, "QRCodeDetector", DetectorObserver),
    ):
        regions = qr_detector.detect_qr_codes(image, diagnostics=actual)
    for entry in calls:
        entry["after_merge"] = [
            any(k["source"] == p["source"] and k["corners"] == p["corners"] for k in regions)
            for p in entry["located"]
        ]
    converted = [p for r in regions if (p := from_corners(r["corners"], image)) is not None]
    require(len(calls) == 1 + actual["window_count"], "Unexpected number of traced detectMulti calls")
    return {
        "calls": calls, "production_regions": regions, "production_diagnostics": actual,
        "evaluation_boxes": match(converted, targets), "adapter_drops": len(regions)-len(converted),
    }


def audit(source, output, trace, sample_names):
    cached = json.loads(source.read_text(encoding="utf-8"))
    current_sha = digest(Path(qr_detector.__file__))
    cfg = cached["configuration"]
    require(cfg["mode"] == "full" and cfg["opencv"]["source_sha256"] == current_sha,
            "Comparison and current production implementation differ")
    index_path = PREPARED / "index.json"
    require(cfg["training"]["snapshot_sha256"] == digest(index_path), "Dataset snapshot changed")
    index = json.loads(index_path.read_text(encoding="utf-8"))["splits"]["val"]
    rows = cached["images"]
    require(len(rows) == 313 and [(r["id"], r["image"], r["targets"]) for r in rows]
            == [(r["id"], r["image"], r["targets"]) for r in index], "Unexpected validation data")
    placements = {Path(r["source"]).name: (r, info) for r, info in zip(rows, index)}
    require(1 <= len(sample_names) <= 12 and len(set(sample_names)) == len(sample_names)
            and all(s in placements for s in sample_names), "Select 1 to 12 distinct validation filenames")
    output.mkdir(parents=True, exist_ok=False)
    result = {
        "mode": "manual_replay" if trace else "cached_and_pixel_checks_only", "source": str(source),
        "source_sha256": digest(source), "production_source_sha256": current_sha,
        "comparison_opencv_package": cfg["environment"]["packages"]["opencv-python"],
        "local_cv2": cv2.__version__, "groups": audit_cached(rows, {r["id"]: r for r in index}),
        "sample_checks": [],
    }
    if trace:
        cv2.setNumThreads(cfg["cpu_threads"])
    for name in sample_names:
        row, info = placements[name]
        pixels, checked = inspect_image(row, info)
        if trace:
            checked["replay"] = trace_native(pixels, row["targets"])
        result["sample_checks"].append(checked)
    path = output / "opencv_audit.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"mode": result["mode"], "groups": result["groups"], "samples": len(sample_names)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, default=DEFAULT_COMPARISON)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trace", action="store_true", help="Manually opt in to native detection on at most 12 images")
    parser.add_argument("--sample", action="append", help="Repeat with validation filenames to select cases")
    args = parser.parse_args()
    require(not args.output.resolve().is_relative_to(args.predictions.resolve().parent),
            "Write the audit outside the original comparison directory")
    audit(args.predictions.resolve(), args.output.resolve(), args.trace, args.sample or SAMPLES)
