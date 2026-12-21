"""F7 B_F4 .50 + SCRFD 1280 .30, followed by geometry duplicate merging."""
from functools import lru_cache
from . import frozen_face as f
from .model_config import model_path, validate_image
from .regions import clip_bbox
from .deduplication import merge_duplicate_regions
from .rotation import rotate_image, inverse_bbox
from .cpu_runtime import configure_opencv
SCORE_THRESHOLD=.50
NMS_THRESHOLD=.30
@lru_cache(maxsize=4)
def _load(a,b):
    try: return f.Detector(a),f.SCRFDDetector(b,1280,.01)
    except Exception as exc: raise ValueError(f'Cannot load F7 models: {exc}') from exc
def detect_rows(image, model_path_arg=None):
    validate_image(image)
    configure_opencv()
    a,b=_load(model_path('yunet',model_path_arg),model_path('scrfd'))
    h,w=image.shape[:2]
    aa=f.nms(f.clip(f.nms(f.raw_a(a,image),.3),w,h),.3)
    bb=b.detect(image)
    return f.fuse(aa[aa[:,4]>=.50],bb[bb[:,4]>=.30])
def detect_faces(image,model_path, *, rotations=(0,90,180,270)):
    validate_image(image)
    if not rotations or any(a not in (0,90,180,270) for a in rotations):
        raise ValueError('rotations must contain 0, 90, 180 or 270')
    h,w=image.shape[:2]
    regions = []
    for angle in dict.fromkeys(rotations):
        rows,origins=detect_rows(rotate_image(image,angle),model_path)
        for p,o in zip(rows,origins):
            box=clip_bbox(*inverse_bbox(p[:4],angle,w,h),w,h)
            if box[2]<=box[0] or box[3]<=box[1]:
                continue
            regions.append(dict(category='face',bbox=box,confidence=float(o[0]['score']),
                                detector_sources=[dict(source,rotation_degrees=angle) for source in o]))
    return merge_duplicate_regions(regions)
