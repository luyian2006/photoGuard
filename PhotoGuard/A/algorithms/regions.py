import math


def clip_bbox(x1, y1, x2, y2, width, height):
    """Integer, clipped, half-open rectangle [x1, y1, x2, y2)."""
    return [max(0, min(width, math.floor(x1))),
            max(0, min(height, math.floor(y1))),
            max(0, min(width, math.ceil(x2))),
            max(0, min(height, math.ceil(y2)))]


def assign_ids(regions, prefix):
    """Top-to-bottom then left-to-right; independent of detector return order."""
    ordered = sorted(regions, key=lambda r: (
        r["bbox"][1], r["bbox"][0], r["bbox"][3], r["bbox"][2],
        tuple(v for point in r.get("corners", []) for v in point),
        r.get("confidence") or 0.0))
    return [dict(region, id=f"{prefix}{i:03d}")
            for i, region in enumerate(ordered, 1)]
