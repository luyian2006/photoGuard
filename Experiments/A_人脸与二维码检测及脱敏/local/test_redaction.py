"""End-to-end selection, pixel invariants, metadata and overlap regression."""
import contextlib
import io
import json
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image

from demo import ROOT, run, parse_selection
from algorithms.image_io import read_image
from algorithms.masks import build_mask, region_mask
from algorithms.redaction import redact

OUT = ROOT / "outputs/stage2_tests"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    log = io.StringIO()
    cases = [
        ("face_solid", "examples/test.jpg", "F001", "solid"),
        ("qr_mosaic", "examples/test.jpg", "Q001", "mosaic"),
        ("mixed_blur", "examples/test.jpg", "F001,Q002", "blur"),
        ("all_solid", "examples/test.jpg", "all", "solid"),
        ("none", "examples/test.jpg", "none", "blur"),
        ("blank", "examples/blank.png", "all", "solid"),
        ("exhibition_face", "test_real/02.jpg", "F010", "mosaic"),
        ("exhibition_qr", "test_real/02.jpg", "Q001", "solid"),
        ("exhibition_mixed", "test_real/02.jpg", "F015,Q001,Q002", "blur"),
        ("exhibition_all", "test_real/02.jpg", "all", "solid"),
        ("exif", "examples/portrait_exif.jpg", "all", "mosaic")]
    report = {}
    for name, filename, selection, method in cases:
        path, folder = ROOT / filename, OUT / name
        original = read_image(path)
        with contextlib.redirect_stdout(log):
            detection = run(path, folder, selection, method)
        record = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        with Image.open(folder / "mask.png") as f:
            mask = np.array(f)
            assert f.mode == "L"
        actual = read_image(folder / "redacted.png")
        assert np.array_equal(actual[mask == 0], original[mask == 0]), name
        assert np.array_equal(actual, redact(original, mask, method)), name
        assert set(np.unique(mask)) <= {0, 255}
        selected = set(record["selected_ids"])
        for region in detection["regions"]:
            base = region_mask(original.shape, region) != 0
            if region["id"] in selected:
                assert np.all(mask[base] == 255), (name, region["id"])
            else:
                assert not np.any(mask[base]), (name, region["id"])
        if selected:
            assert np.any(actual != original), name
        else:
            assert not mask.any() and np.array_equal(actual, original)
        for filename in ("preview.png", "mask.png", "redacted.png"):
            with Image.open(folder / filename) as im:
                im.load()
                assert im.size == (original.shape[1], original.shape[0])
                assert not im.getexif() and "exif" not in im.info
        report[name] = {"selected_ids": sorted(selected), "method": method,
                        "outside_mask_identical": True, "mask_pixels": int((mask != 0).sum())}

    # Neighbor protection: expansion is clipped against an unselected face.
    regions = [dict(id="F001", category="face", bbox=[5, 5, 15, 15]),
               dict(id="F002", category="face", bbox=[17, 5, 27, 15])]
    mask = build_mask((40, 40, 3), regions, ["F001"], expand=6)
    assert mask[5:15, 5:15].all() and not mask[5:15, 17:27].any()
    regions[1]["bbox"] = [10, 10, 25, 25]
    mask = build_mask((40, 40, 3), regions, ["F001", "F002"])
    original = np.arange(40 * 40 * 3, dtype=np.uint8).reshape(40, 40, 3)
    snapshot = original.copy()
    for method in ("solid", "mosaic", "blur"):
        result = redact(original, mask, method)
        assert np.array_equal(result[mask == 0], original[mask == 0])
        assert np.array_equal(original, snapshot)
    try:
        build_mask(original.shape, regions, ["F001"])
        raise AssertionError("Ambiguous selected/unselected overlap must be rejected")
    except ValueError:
        pass
    clipped = region_mask((20, 20), dict(category="face", bbox=[-10, -4, 30, 35]))
    assert clipped.all()
    clipped = region_mask((20, 20), dict(category="qr", corners=[[-5,-5],[30,-5],[30,30],[-5,30]]))
    assert clipped.all()
    # CLI selection, all, invalid ID and interactive retry use the actual entry point.
    base = [sys.executable, str(ROOT / "demo.py"), "--input", str(ROOT / "examples/test.jpg")]
    for name, args, stdin, expected in (
        ("cli_selected", ["--select", "Q001", "--method", "mosaic"], None, 0),
        ("cli_all", ["--all"], None, 0),
        ("cli_invalid", ["--select", "F999"], None, 1),
        ("cli_interactive", [], "F999\nnone\n", 0)):
        completed = subprocess.run(base + ["--output", str(OUT / name)] + args,
                                   input=stdin, text=True, encoding="utf-8", errors="replace",
                                   capture_output=True, timeout=60)
        assert completed.returncode == expected, completed.stderr
        if "invalid" in name or "interactive" in name:
            assert "Unknown IDs: F999" in completed.stdout + completed.stderr
        if name == "cli_invalid":
            assert not (OUT / name / "redacted.png").exists()
        report[name] = {"exit_code": completed.returncode}
    report["neighbor_protection_overlap_clipping"] = "passed"
    (OUT / "validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (OUT / "runs.log").write_text(log.getvalue(), encoding="utf-8")
    print("ALL STAGE 2 CHECKS PASSED:", len(cases), "image cases + geometry and CLI checks")


if __name__ == "__main__":
    main()
