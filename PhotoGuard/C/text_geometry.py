"""Conservative oriented masks for individual oblique OCR lines."""
import cv2
import numpy as np


def oriented_text_corners(row, pick, size=None):
    core = row["bbox"]
    if row.get("_core", core) != core or len(row.get("hits", ())) > 1:
        return None
    corners = np.asarray(row.get("corners", ()), dtype=np.float32)
    if corners.shape != (4, 2) or not np.isfinite(corners).all():
        return None
    if not cv2.isContourConvex(corners):
        return None
    x, y, r, b = pick["bbox"]
    l, t, u, v = core
    if not (x <= l < u <= r and y <= t < v <= b):
        return None
    center, (a, z), angle = cv2.minAreaRect(corners)
    short = min(a, z)
    tilt = min(angle % 90, 90 - angle % 90)
    if short < 8 or max(a, z) < 2.5 * short or tilt < 10:
        return None
    if cv2.contourArea(corners) < .8 * a * z:
        return None
    pad = max(3, .23 * short)
    points = cv2.boxPoints((center, (a + 2*pad, z + 2*pad), angle))
    width, height = size or (-1, -1)
    if ((x > 0 and points[:, 0].min() < x) or (r != width and points[:, 0].max() >= r)
            or (y > 0 and points[:, 1].min() < y) or (b != height and points[:, 1].max() >= b)):
        return None
    if size:
        image = np.array([[0,0],[width,0],[width,height],[0,height]], np.float32)
        _, clipped = cv2.intersectConvexConvex(points, image)
        if clipped is None:
            return None
        points = cv2.convexHull(clipped).reshape(-1, 2)
        points = np.clip(points, [0,0], [width,height]).astype(np.float32)
    area = cv2.contourArea(points)
    if len(points) < 3 or not cv2.contourArea(corners) <= area <= .72 * (r-x) * (b-y):
        return None
    return points.tolist()


def text_polygon_mask(shape, corners):
    mask = np.zeros(shape[:2], np.uint8)
    points = np.rint(np.asarray(corners) * 16).astype(np.int32)
    cv2.fillConvexPoly(mask, points, 255, shift=4)
    return mask
