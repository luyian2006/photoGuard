"""Validate B display fixtures with stdlib only, including cross-field geometry."""
import argparse
import json
from pathlib import Path


def validate_document(document):
    if not isinstance(document, dict) or set(document) != {"image", "detections"}:
        raise ValueError("display document must contain exactly image and detections")
    image = document["image"]
    if (not isinstance(image, dict) or type(image.get("width")) is not int
            or type(image.get("height")) is not int or min(image["width"], image["height"]) < 1):
        raise ValueError("image dimensions must be positive integers")
    seen = set()
    for detection in document["detections"]:
        required = {"id", "category", "bbox", "text", "detectionType", "matchReason"}
        if set(detection) != required:
            raise ValueError("unexpected display detection fields")
        if not isinstance(detection["id"], str) or not detection["id"] or detection["id"] in seen:
            raise ValueError("detection IDs must be unique non-empty strings")
        seen.add(detection["id"])
        if detection["category"] != "text" or not isinstance(detection["text"], str):
            raise ValueError("invalid text detection")
        bbox = detection["bbox"]
        if (not isinstance(bbox, list) or len(bbox) != 4
                or any(type(value) is not int for value in bbox)
                or not (0 <= bbox[0] < bbox[2] <= image["width"]
                        and 0 <= bbox[1] < bbox[3] <= image["height"])):
            raise ValueError("bbox must be an in-bounds half-open rectangle")
        if detection["detectionType"] is not None and not isinstance(detection["detectionType"], str):
            raise ValueError("detectionType must be string or null")
        if detection["matchReason"] is not None and not isinstance(detection["matchReason"], str):
            raise ValueError("matchReason must be string or null")
    return {"width": image["width"], "height": image["height"], "detections": len(seen)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path, nargs="?", default=Path("contracts/fixtures/candidate.display.json"))
    args = parser.parse_args()
    result = validate_document(json.loads(args.path.read_text(encoding="utf-8")))
    print(json.dumps({"valid": True, **result}, ensure_ascii=False))


if __name__ == "__main__":
    main()
