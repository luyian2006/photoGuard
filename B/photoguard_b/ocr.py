"""Local CPU OCR adapter; no annotation-tool or web imports."""
import os
import time
from pathlib import Path

from .rules import suggest, apply_region_rules

ROOT = Path(__file__).resolve().parents[1]


class TextDetector:
    def __init__(self, models=None, *, recognition_mkldnn=False):
        os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(ROOT / "models" / "paddlex"))
        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
        from paddleocr import PaddleOCR
        models = Path(models or ROOT / "pretrained")
        for name in ("PP-OCRv5_mobile_det", "PP-OCRv5_mobile_rec"):
            if not (models / name / "inference.pdiparams").is_file():
                raise FileNotFoundError(f"Missing local model: {models / name}")
        start = time.perf_counter()
        options = {}
        if recognition_mkldnn:
            # Keep localization on Paddle. Its oneDNN path fails on some Windows builds.
            from paddlex.inference import load_pipeline_config
            pipeline = load_pipeline_config("OCR")
            pipeline["SubModules"]["TextRecognition"]["engine_config"] = {
                "paddle_static": {"run_mode": "mkldnn", "cpu_threads": 4,
                                  "mkldnn_cache_capacity": 10}
            }
            options["paddlex_config"] = pipeline
        self.engine = PaddleOCR(
            text_detection_model_name="PP-OCRv5_mobile_det",
            text_detection_model_dir=str(models / "PP-OCRv5_mobile_det"),
            text_recognition_model_name="PP-OCRv5_mobile_rec",
            text_recognition_model_dir=str(models / "PP-OCRv5_mobile_rec"),
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
            device="cpu", enable_mkldnn=False, cpu_threads=4, **options,
        )
        self.load_seconds = time.perf_counter() - start

    def detect(self, bgr, student_pattern=None):
        """Input: EXIF-corrected uint8 HxWx3 BGR; output: original-coordinate text regions."""
        import numpy as np
        if not isinstance(bgr, np.ndarray) or bgr.dtype != np.uint8 or bgr.ndim != 3 or bgr.shape[2] != 3:
            raise ValueError("Expected uint8 HxWx3 BGR array")
        height, width = bgr.shape[:2]
        regions = []
        for result in self.engine.predict(bgr):
            for text, score, polygon in zip(result["rec_texts"], result["rec_scores"], result["rec_polys"]):
                points = np.array(polygon, dtype=float)
                points[:, 0] = np.clip(points[:, 0], 0, width)
                points[:, 1] = np.clip(points[:, 1], 0, height)
                hits = suggest(text, student_pattern=student_pattern)
                regions.append({
                    "id": f"T{len(regions)+1:04d}", "category": "text",
                    "corners": points.tolist(),
                    "bbox": [int(np.floor(points[:, 0].min())), int(np.floor(points[:, 1].min())),
                             int(np.ceil(points[:, 0].max())), int(np.ceil(points[:, 1].max()))],
                    "text": text, "confidence": float(score),
                    "sensitive_type": hits[0]["category"] if hits else None,
                    "hits": hits, "source": "paddleocr",
                })
        return apply_region_rules(regions,student_pattern)
