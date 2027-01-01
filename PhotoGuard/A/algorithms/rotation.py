"""Clockwise quarter turns and inverse half-open rectangle coordinates."""
import cv2


def rotate_image(image, angle):
    if angle == 0:
        return image
    flags = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180,
             270: cv2.ROTATE_90_COUNTERCLOCKWISE}
    if angle not in flags:
        raise ValueError("Only 0, 90, 180, 270 degree rotations are supported")
    return cv2.rotate(image, flags[angle])


def inverse_bbox(box, angle, width, height):
    x1, y1, x2, y2 = box
    if angle == 0:
        return list(box)
    if angle == 90:
        return [y1, height - x2, y2, height - x1]
    if angle == 180:
        return [width - x2, height - y2, width - x1, height - y1]
    if angle == 270:
        return [width - y2, x1, width - y1, x2]
    raise ValueError("Only 0, 90, 180, 270 degree rotations are supported")
