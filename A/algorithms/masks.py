"""Binary masks in EXIF-normalized original coordinates."""
import cv2
import numpy as np


def region_mask(shape, region):
    height, width = shape[:2]
    mask = np.zeros((height, width), dtype=np.uint8)
    points = np.asarray(region.get("corners", []), dtype=np.float64)
    valid = points.shape == (4, 2) and np.isfinite(points).all() and abs(cv2.contourArea(points.astype(np.float32))) > 0
    if region["category"] == "face" or (region["category"] in ("qr", "text") and not valid):
        x1, y1, x2, y2 = region["bbox"]
        x1, y1 = max(0, int(np.floor(x1))), max(0, int(np.floor(y1)))
        x2, y2 = min(width, int(np.ceil(x2))), min(height, int(np.ceil(y2)))
        if x2 > x1 and y2 > y1:
            mask[y1:y2, x1:x2] = 255
    elif region["category"] in ("qr", "text"):
        points = np.asarray(region["corners"], dtype=np.float64)
        if points.shape != (4, 2) or not np.isfinite(points).all():
            raise ValueError("Region corners must be four finite points")
        # fillPoly clips at canvas boundaries; fixed-point vertices preserve subpixel geometry.
        limit = 2**25
        points = np.rint(np.clip(points, -limit, limit) * 16).astype(np.int32)
        cv2.fillPoly(mask, [points], 255, shift=4)
    else:
        raise ValueError(f"Unsupported category: {region['category']}")
    return mask


def build_mask(shape, regions, selected_ids, expand=4):
    if not isinstance(expand, int) or not 0 <= expand <= 100:
        raise ValueError("expand must be an integer from 0 to 100 pixels")
    selected = set(selected_ids)
    unknown = selected - {r["id"] for r in regions}
    if unknown:
        raise ValueError("Unknown IDs: " + ", ".join(sorted(unknown)))
    base = np.zeros(shape[:2], np.uint8)
    protected = np.zeros_like(base)
    for region in regions:
        target = base if region["id"] in selected else protected
        cv2.bitwise_or(target, region_mask(shape, region), dst=target)
    if np.any((base != 0) & (protected != 0)):
        # Both promises cannot hold at overlapping pixels: fail instead of silently
        # damaging an unselected region or leaving holes in a selected QR code.
        raise ValueError("Selected and unselected regions overlap. Select both overlapping IDs or neither.")
    if expand:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * expand + 1, 2 * expand + 1))
        mask = cv2.dilate(base, kernel)
    else:
        mask = base.copy()
    mask[protected != 0] = 0
    return mask
