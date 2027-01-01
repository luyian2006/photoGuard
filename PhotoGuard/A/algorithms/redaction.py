"""Always pass normalized original pixels; never feed a previous redaction back in."""
import cv2
import numpy as np


def redact(original, mask, method="solid", strength=60):
    if method not in ("solid", "mosaic", "blur"):
        raise ValueError("method must be solid, mosaic or blur")
    if not 1 <= strength <= 100:
        raise ValueError("strength must be from 1 to 100")
    if mask.shape != original.shape[:2] or mask.dtype != np.uint8:
        raise ValueError("Mask must be uint8 and match the image dimensions")
    if not np.isin(mask, [0, 255]).all():
        raise ValueError("Mask must contain only 0 and 255")
    result = original.copy()
    if method == "solid":
        result[mask != 0] = (0, 0, 0)
        return result
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    for label in range(1, count):
        x, y, width, height, _ = stats[label]
        source = original[y:y + height, x:x + width]
        size = min(width, height)
        if method == "mosaic":
            block = max(2, int(round(size * strength / 200)))
            small = cv2.resize(source, (max(1, width // block), max(1, height // block)),
                               interpolation=cv2.INTER_AREA)
            processed = cv2.resize(small, (width, height), interpolation=cv2.INTER_NEAREST)
        else:
            sigma = max(.5, size * strength / 400)
            processed = cv2.GaussianBlur(source, (0, 0), sigmaX=sigma, sigmaY=sigma,
                                         borderType=cv2.BORDER_REPLICATE)
        selected = labels[y:y + height, x:x + width] == label
        result[y:y + height, x:x + width][selected] = processed[selected]
    return result
