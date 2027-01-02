"""Run after verify.py: geometry, coverage and real-image compensation regression."""
import json
from pathlib import Path
from statistics import median

import cv2
import numpy as np

from algorithms.image_io import read_image
from algorithms.qr_detector import (detect_qr_codes, generate_windows, merge_regions,
                                     polygon_iou, MAX_WINDOWS)
from algorithms.regions import assign_ids

ROOT = Path(__file__).resolve().parent


def check_geometry():
    for width, height in ((1, 1), (100, 900), (320, 320), (321, 321),
                          (1448, 1086), (10000, 8000), (40000, 200)):
        windows = generate_windows(width, height)
        assert len(windows) <= MAX_WINDOWS and len(windows) == len(set(windows))
        # An empty local list means the already-tested full image covers everything.
        if not windows:
            assert width <= 320 and height <= 320
            continue
        for axis, end_axis, limit in ((0, 2, width), (1, 3, height)):
            intervals = sorted(set((r[axis], r[end_axis]) for r in windows))
            assert intervals[0][0] == 0 and intervals[-1][1] == limit
            assert all(b[0] <= a[1] for a, b in zip(intervals, intervals[1:]))
        assert len(windows) == len({(r[0], r[2]) for r in windows}) * len({(r[1], r[3]) for r in windows})
    square = np.array([[0, 0], [100, 0], [100, 100], [0, 100]], np.float32)
    assert polygon_iou(square, square[::-1]) > .99
    assert polygon_iou(square, square + [105, 0]) == 0
    # Parallel thin polygons have overlapping bounding boxes but no polygon overlap.
    a = [[0, 0], [100, 100], [100, 110], [0, 10]]
    b = [[0, 20], [100, 120], [100, 130], [0, 30]]
    assert polygon_iou(a, b) == 0
    def region(p, source):
        return dict(corners=np.asarray(p).tolist(), source=source, bbox=[0, 0, 100, 100],
                    sources=[dict(source=source, window=[0, 0, 320, 320])])
    merged = merge_regions([region(square + 1, "local_crop"), region(square, "full_image"),
                            region(square + [105, 0], "local_crop")])
    assert len(merged) == 2 and merged[0]["source"] == "full_image"
    assert np.array_equal(merged[0]["corners"], square)


def main():
    check_geometry()
    report = {"geometry_and_window_checks": "passed", "tests": {}}
    for name, path, expected in (
        ("exhibition", "test_real/02.jpg", 2),
        ("synthetic", "examples/test.jpg", 2),
        ("two_faces", "examples/two_faces.png", 0),
        ("blank", "examples/blank.png", 0)):
        image = read_image(ROOT / path)
        runs, reference = [], None
        for _ in range(3):
            metrics = {}
            regions = assign_ids(detect_qr_codes(image, metrics), "Q")
            assert len(regions) == expected
            assert [r["id"] for r in regions] == [f"Q{i:03d}" for i in range(1, expected + 1)]
            signature = [(r["id"], r["bbox"]) for r in regions]
            assert reference is None or signature == reference
            reference = signature
            runs.append(metrics)
        if name == "exhibition":
            left, right = regions
            assert left["source"] == "local_crop" and right["source"] == "full_image"
            known_left = [[403.633,396.796],[497.917,386.604],[517.537,493.936],[421.732,505.391]]
            assert polygon_iou(left["corners"], known_left) > .95
            ok, full = cv2.QRCodeDetector().detectMulti(image)
            assert ok and any(np.array_equal(right["corners"], p) for p in full)
            x1, y1, x2, y2 = left["sources"][0]["window"]
            ok, local = cv2.QRCodeDetector().detectMulti(image[y1:y2, x1:x2])
            assert ok and any(np.allclose(left["corners"], p + [x1, y1], atol=1e-4) for p in local)
            assert metrics["duplicates_removed"] >= 2
        report["tests"][name] = {"runs": runs, "regions": regions,
            "median_ms": {key: median(r[key] for r in runs)
                          for key in ("full_image_ms", "local_crop_ms", "merge_ms", "total_ms")}}
    output = ROOT / "outputs/qr_compensation_validation.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for name, result in report["tests"].items():
        print(name, result["median_ms"])
    print("ALL QR COMPENSATION CHECKS PASSED")


if __name__ == "__main__":
    main()
