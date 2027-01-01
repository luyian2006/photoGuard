"""Bound intermediate allocations while preserving original-coordinate outputs."""
import cv2


def bounded_image(image, max_side=1600):
    h, w = image.shape[:2]
    if max(h, w) <= max_side:
        return image
    scale = max_side / max(h, w)
    return cv2.resize(image, (max(1, round(w*scale)), max(1, round(h*scale))),
                      interpolation=cv2.INTER_AREA)


def allocation_failure(exc):
    message = str(exc).lower()
    return isinstance(exc, MemoryError) or any(token in message for token in (
        'bad allocation', 'failed to allocate', 'not enough memory',
        'out of memory', 'insufficient memory', 'outofmemoryerror', 'bad_alloc'))


def local_windows(width, height, side=768, max_windows=9):
    """Overlapping views covering the image with a fixed upper work budget."""
    import math
    while True:
        ww, hh = min(side, width), min(side, height)
        stride = max(1, int(side*.75))
        xs = sorted(set(range(0, width-ww+1, stride)) | {width-ww})
        ys = sorted(set(range(0, height-hh+1, stride)) | {height-hh})
        if len(xs)*len(ys) <= max_windows:
            return [[x,y,x+ww,y+hh] for y in ys for x in xs
                    if (x,y,x+ww,y+hh) != (0,0,width,height)]
        side = math.ceil(side*1.25)
