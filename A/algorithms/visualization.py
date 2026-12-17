import cv2
import numpy as np


def draw_regions(image, regions):
    preview = image.copy()
    height, width = image.shape[:2]
    for region in regions:
        x1, y1, x2, y2 = region["bbox"]
        color = (60, 210, 60) if region["category"] == "face" else (0, 170, 255)
        if region["category"] == "face" or not region.get("corners"):
            cv2.rectangle(preview, (x1, y1), (x2 - 1, y2 - 1), color, 2)
        else:
            polygon = np.rint(region["corners"]).astype(np.int32)
            cv2.polylines(preview, [polygon], True, color, 2, cv2.LINE_AA)
        label = region["id"]
        if region["confidence"] is not None:
            label += f" {region['confidence']:.3f}"
        (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, .55, 1)
        tx = max(0, min(x1, width - tw - 4))
        ty = min(height - baseline - 3, max(th + 4, y1 - 6))
        cv2.rectangle(preview, (tx, ty - th - 3),
                      (tx + tw + 3, ty + baseline + 2), (25, 25, 25), -1)
        cv2.putText(preview, label, (tx + 1, ty), cv2.FONT_HERSHEY_SIMPLEX,
                    .55, color, 1, cv2.LINE_AA)
    return preview
