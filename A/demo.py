import argparse
import json
from pathlib import Path

import cv2
from PIL import UnidentifiedImageError

from algorithms.image_io import read_image, save_image, save_mask
from algorithms.masks import build_mask
from algorithms.redaction import redact
from algorithms.face_detector import detect_faces, SCORE_THRESHOLD, NMS_THRESHOLD
from algorithms.qr_detector import DETECTOR_NAME, detect_qr_codes
from algorithms.regions import assign_ids
from algorithms.visualization import draw_regions
from algorithms.model_config import model_path
from algorithms.deduplication import POLICY

ROOT = Path(__file__).resolve().parent


def parse_selection(value, regions):
    available = {r["id"] for r in regions}
    value = value.strip()
    if value.lower() == "all":
        return [r["id"] for r in regions]
    if value.lower() == "none":
        return []
    ids = {part.strip().upper() for part in value.split(",")}
    unknown = ids - available
    if unknown:
        raise ValueError("Unknown IDs: " + ", ".join(sorted(unknown)) +
                         ". Available: " + (", ".join(sorted(available)) or "none"))
    return [r["id"] for r in regions if r["id"] in ids]


def run(input_path, output_dir=ROOT / "outputs", selection="none", method="solid", strength=60, expand=4):
    input_path, output_dir = Path(input_path).resolve(), Path(output_dir).resolve()
    # Never overwrite an input, even when it is named preview.png.
    if input_path in tuple(output_dir / name for name in
                           ("preview.png", "detections.json", "mask.png", "redacted.png", "run.json")):
        raise ValueError("Input overlaps an output path; choose another --output directory.")
    image = read_image(input_path)
    faces = assign_ids(detect_faces(image, model_path('yunet')), "F")
    qr_diagnostics = {}
    codes = assign_ids(detect_qr_codes(image, qr_diagnostics), "Q")
    regions = faces + codes
    print(f"Faces: {len(faces)}; QR codes: {len(codes)}")
    for region in regions:
        print(f"{region['id']} {region['category']} bbox={region['bbox']} confidence={region['confidence']}")
    if selection is None:
        if not regions:
            selection = "none"
        else:
            while True:
                try:
                    selection = input("Select IDs (F001,Q002), all or none: ")
                    parse_selection(selection, regions)
                    break
                except ValueError as exc:
                    print(exc)
                except EOFError as exc:
                    raise ValueError("No interactive input; use --all or --select none/IDs") from exc
    selected_ids = parse_selection(selection, regions)
    mask = build_mask(image.shape, regions, selected_ids, expand)
    redacted = redact(image, mask, method, strength)
    result = {
        "input": str(input_path),
        "image": {"width": image.shape[1], "height": image.shape[0],
                  "coordinate_space": "EXIF-corrected original image",
                  "bbox_format": "[x1, y1, x2, y2)"},
        "detectors": {"face": "F7 raw .50/.30 + source-specific quality gates; bounded rotations + dark-proposal rescue",
                      "face_rotations_clockwise": [0,90,180,270],
                      "score_threshold": SCORE_THRESHOLD, "nms_threshold": NMS_THRESHOLD,
                      "qr": DETECTOR_NAME, "opencv": cv2.__version__},
        "qr_diagnostics": qr_diagnostics,
        "postprocessing": {"policy": POLICY,
                           "face_candidates_before_merge": sum(r.get("merged_candidates", 1) for r in faces),
                           "qr_candidates_before_merge": sum(r.get("merged_candidates", 1) for r in codes),
                           "box_policy": "fixed-anchor union; QR square-edge coverage compensation"},
        "counts": {"face": len(faces), "qr": len(codes)}, "regions": regions}
    output_dir.mkdir(parents=True, exist_ok=True)
    save_image(output_dir / "preview.png", draw_regions(image, regions))
    save_mask(output_dir / "mask.png", mask)
    save_image(output_dir / "redacted.png", redacted)
    record = dict(result, selected_ids=selected_ids, method=method, strength=strength,
                  expand_pixels=expand, mask_pixels=int((mask != 0).sum()),
                  metadata_policy="PNG encoded from fresh pixels; no source EXIF/GPS copied",
                  output_files=["preview.png", "mask.png", "redacted.png", "run.json", "detections.json"])
    (output_dir / "run.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    (output_dir / "detections.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print(f"Selected: {selected_ids}; method: {method}; mask pixels: {record['mask_pixels']}")
    print("QR timing (ms): " + json.dumps(qr_diagnostics))
    print(f"Preview: {output_dir / 'preview.png'}")
    print(f"JSON: {output_dir / 'detections.json'}")
    return result


def main():
    parser = argparse.ArgumentParser(description="PhotoGuard A: detect, select and redact regions.")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--all", action="store_true", help="Redact all detected regions")
    choice.add_argument("--select", help="Comma-separated IDs, or none")
    parser.add_argument("--method", choices=("solid", "mosaic", "blur"), default="solid")
    parser.add_argument("--strength", type=int, choices=range(1, 101), default=60, metavar="1..100")
    parser.add_argument("--expand", type=int, choices=range(101), default=4, metavar="0..100")
    args = parser.parse_args()
    try:
        run(args.input, args.output, "all" if args.all else args.select, args.method, args.strength, args.expand)
    except (OSError, ValueError, cv2.error, UnidentifiedImageError) as exc:
        parser.exit(1, f"Detection failed: {exc}\n")


if __name__ == "__main__":
    main()

