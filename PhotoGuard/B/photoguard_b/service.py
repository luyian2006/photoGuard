"""Stable Python boundary for one EXIF-normalized image at a time."""
from io import BytesIO
from pathlib import Path

from .c_adapter import to_c_display
from .ocr import TextDetector


class InvalidImage(ValueError):
    pass


def decode(source):
    from PIL import Image, ImageOps
    import numpy as np
    try:
        with Image.open(BytesIO(source) if isinstance(source, bytes) else Path(source)) as im:
            if im.format not in ("PNG", "JPEG") or im.width * im.height > 16000000 or getattr(im, "is_animated", False):
                raise InvalidImage()
            rgb = ImageOps.exif_transpose(im).convert("RGB")
            return np.asarray(rgb)[:, :, ::-1].copy()
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError) as exc:
        raise InvalidImage() from exc


class TextService:
    """Inject a detector factory and an optional region classifier at startup."""
    def __init__(self, factory=TextDetector, classify=None):
        self.factory = factory
        self.classify = classify
        self.detector = None

    def detect_for_c(self, source, *, sensitive_only=True):
        return self.detect_bgr(decode(source), sensitive_only=sensitive_only)

    def detect_bgr(self, bgr, *, sensitive_only=True):
        if self.detector is None:
            self.detector = self.factory()
        regions = self.detector.detect(bgr)
        if self.classify is not None:
            regions = self.classify(regions)
        h, w = bgr.shape[:2]
        return {"regions": regions, "display": to_c_display(regions, w, h, sensitive_only=sensitive_only)}
