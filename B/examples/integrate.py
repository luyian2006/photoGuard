"""Minimal real OCR -> C display fixture; run from B/."""
import json
from pathlib import Path
import sys

from PIL import Image, ImageOps
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from photoguard_b.runtime import configured_service


def main():
    root = Path(__file__).resolve().parents[1]
    with Image.open(root / "examples/email.png") as raw:
        image = ImageOps.exif_transpose(raw).convert("RGB")
    result = configured_service().detect_bgr(np.asarray(image)[:, :, ::-1].copy())
    regions, display = result["regions"], result["display"]
    output = root / "outputs/integration-smoke"
    output.mkdir(parents=True, exist_ok=True)
    (output / "c-display.json").write_text(json.dumps(display,ensure_ascii=False,indent=2),encoding="utf-8")
    assert any("email" == hit["category"] for region in regions for hit in region["hits"])
    print(f"OCR -> C mapping OK: {len(regions)} text regions, {len(display['detections'])} candidates")


if __name__ == "__main__":
    main()
