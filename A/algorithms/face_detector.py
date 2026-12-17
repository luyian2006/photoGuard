"""F7 frozen B_F4 native .50 + SCRFD 1280 .30; detection only."""
from functools import lru_cache
from . import frozen_face as f
from .model_config import model_path, validate_image
from .regions import clip_bbox
SCORE_THRESHOLD=.50
NMS_THRESHOLD=.30
@lru_cache(maxsize=4)
def _load(a,b):
    try: return f.Detector(a),f.SCRFDDetector(b,1280,.01)
    except Exception as exc: raise ValueError(f'Cannot load F7 models: {exc}') from exc
def detect_rows(image, model_path_arg=None):
    validate_image(image)
    a,b=_load(model_path('yunet',model_path_arg),model_path('scrfd'))
    h,w=image.shape[:2]
    aa=f.nms(f.clip(f.nms(f.raw_a(a,image),.3),w,h),.3)
    bb=b.detect(image)
    return f.fuse(aa[aa[:,4]>=.50],bb[bb[:,4]>=.30])
def detect_faces(image,model_path):
    rows,origins=detect_rows(image,model_path)
    h,w=image.shape[:2]
    return [dict(category='face',bbox=clip_bbox(*p[:4],w,h),confidence=float(o[0]['score']),detector_sources=o) for p,o in zip(rows,origins)]
