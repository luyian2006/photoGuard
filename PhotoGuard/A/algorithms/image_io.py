from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps


def read_image(path):
    """Return contiguous BGR pixels in EXIF-corrected original resolution."""
    with Image.open(path) as source:
        rgb = np.array(ImageOps.exif_transpose(source).convert("RGB"))
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def save_image(path, bgr):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).save(path)


def save_mask(path, mask):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(mask).save(path)
