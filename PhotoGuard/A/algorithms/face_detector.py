"""Frozen F7 rows plus bounded multiview inference and precision/coverage policy."""
from functools import lru_cache
import threading
from . import frozen_face as f
from .model_config import model_path, validate_image
from .model_config import model_path as resolve_model_path
from .regions import clip_bbox
from .deduplication import merge_duplicate_regions
from .rotation import rotate_image, inverse_bbox
from .cpu_runtime import configure_opencv
from .inference_limits import bounded_image, allocation_failure
SCORE_THRESHOLD=.50
NMS_THRESHOLD=.30
_INFERENCE_LOCK=threading.RLock()
@lru_cache(maxsize=4)
def _load(a,b):
    # Suppressed rows are processed in descending score order: rows below the
    # public .30 floor cannot suppress a retained row. Filter before the costly
    # duplicate scan rather than after it (identical >=.30 proposals).
    try: return f.Detector(a),f.SCRFDDetector(b,1280,.30)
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
    with _INFERENCE_LOCK:
        return _detect_faces(image,model_path,rotations=rotations)


def reliable_face(region):
    """Use source-specific gates; never compare the two raw model scores."""
    sources=region.get('detector_sources',[])
    a=max((s['score'] for s in sources if s['source']=='A'),default=0)
    b=max((s['score'] for s in sources if s['source']=='B'),default=0)
    box=region.get('bbox')
    if box and max(box[2]-box[0],box[3]-box[1])<=48:
        scaled=max((s['score'] for s in sources if s['source']=='A'
                    and s.get('scale',1)>1),default=0)
        scales={s['scale'] for s in sources if s['source']=='A'
                and s.get('scale',1)>1 and s['score']>=.6}
        # A 384px scene cannot supply cross-rotation support for most upright
        # 8-16px faces. Confirm them at two bounded sampling scales instead.
        # Source scores remain separate; low-score textures still need support.
        views={s.get('rotation_degrees',0) for s in sources
               if s['score'] >= (.8 if s['source']=='A' else .6)}
        return (a>=.9 or b>=.9
                or (scaled>=.65 and b>=.4 and len(scales)>=2)
                or (scaled>=.8 and len(scales)>=2)
                or (a>=.8 and b>=.6 and len(views)>=2))
    raw_b=max((s['score'] for s in sources if s['source']=='B' and not s.get('enhancement')),default=0)
    gamma_b=max((s['score'] for s in sources if s['source']=='B' and s.get('enhancement')=='gamma'),default=0)
    dark_confirmed=(raw_b>=.4 and gamma_b>=.5) or (raw_b>=.45 and gamma_b>=.4)
    return a>=.85 or b>=.65 or (a>=.65 and b>=.45) or dark_confirmed


def _detect_faces(image,model_path, *, rotations):
    validate_image(image)
    if not rotations or any(a not in (0,90,180,270) for a in rotations):
        raise ValueError('rotations must contain 0, 90, 180 or 270')
    h,w=image.shape[:2]
    regions = []
    # Resize once BEFORE rotation; never allocate four full-resolution blobs.
    view=bounded_image(image,1600)
    for angle in dict.fromkeys(rotations):
        for limit in (1600,960,640):
            current=bounded_image(view,limit)
            try:
                rows,origins=detect_rows(rotate_image(current,angle),model_path)
                break
            except Exception as exc:
                if not allocation_failure(exc) or limit==640:
                    raise
        vh,vw=current.shape[:2]
        for p,o in zip(rows,origins):
            raw_box=inverse_bbox(p[:4],angle,vw,vh)
            box=clip_bbox(*[value*(w/vw if i%2==0 else h/vh) for i,value in enumerate(raw_box)],w,h)
            if box[2]<=box[0] or box[3]<=box[1]:
                continue
            regions.append(dict(category='face',bbox=box,confidence=float(o[0]['score']),
                                detector_sources=[dict(source,rotation_degrees=angle) for source in o]))
    grouped=merge_duplicate_regions(regions)
    scaled=_scale_proposals(image,model_path,rotations)
    if scaled:
        regions.extend(scaled)
        grouped=merge_duplicate_regions(regions)
        _tighten_small_faces(grouped)
    # A stronger precision policy must not simply discard backlit faces.
    # Recheck dark moderate-score proposals using gamma-corrected input. Only
    # geometrically corroborated existing targets may be rescued this way.
    import cv2
    import numpy as np
    dark=[]
    for region in grouped:
        x1,y1,x2,y2=region['bbox']
        b=max((s['score'] for s in region['detector_sources'] if s['source']=='B'),default=0)
        if (not reliable_face(region) and b>=.4 and max(x2-x1,y2-y1)>48
                and float(image[y1:y2,x1:x2].mean())<150):
            shadow=bounded_image(image[y1:y2,x1:x2],128)
            if float(np.percentile(cv2.cvtColor(shadow,cv2.COLOR_BGR2GRAY),25))<100:
                dark.append(region)
    rescued=[]
    if dark:
        enhanced=cv2.LUT(bounded_image(view,960),np.array([
            round(255*(v/255)**.5) for v in range(256)],dtype=np.uint8))
        angles=list(dict.fromkeys(s['rotation_degrees'] for r in dark
                    for s in r['detector_sources'] if s['source']=='B' and s['score']>=.4))[:2]
        for angle in angles:
            current=enhanced
            try:
                rows,origins=detect_rows(rotate_image(current,angle),model_path)
            except Exception as exc:
                if not allocation_failure(exc):
                    raise
                current=bounded_image(enhanced,640)
                rows,origins=detect_rows(rotate_image(current,angle),model_path)
            eh,ew=current.shape[:2]
            for p,o in zip(rows,origins):
                box=inverse_bbox(p[:4],angle,ew,eh)
                box=clip_bbox(*[v*(w/ew if i%2==0 else h/eh) for i,v in enumerate(box)],w,h)
                candidate=dict(category='face',bbox=box,confidence=float(o[0]['score']),
                    detector_sources=[dict(s,rotation_degrees=angle,enhancement='gamma') for s in o])
                gamma_b=max((s['score'] for s in o if s['source']=='B'),default=0)
                if (reliable_face(candidate) or gamma_b>=.4) and any(len(merge_duplicate_regions([r,candidate]))==1 for r in dark):
                    rescued.append(candidate)
    if rescued:
        grouped=merge_duplicate_regions(regions+rescued)
        _tighten_small_faces(grouped)
    return [r for r in grouped if reliable_face(r)]


def _tighten_small_faces(regions):
    """Keep a resolved small-face box after every merge, including gamma rescue."""
    for region in regions:
        box=region['bbox']
        if max(box[2]-box[0],box[3]-box[1])>48:
            continue
        samples=[s for s in region['detector_sources'] if s.get('scale',1)>1]
        if samples:
            best=max(samples,key=lambda s:s['score'])
            if best['score']>=.65:
                region['bbox']=list(best['bbox'])


def _scale_proposals(image,path,rotations):
    """Resolve tiny faces on bounded YuNet grids, retaining source coordinates."""
    import cv2
    h,w=image.shape[:2]
    if max(h,w)>800:
        return []
    a,_=_load(resolve_model_path('yunet',path),resolve_model_path('scrfd'))
    regions=[]
    for factor in dict.fromkeys(min(s,1280/max(h,w)) for s in (2,3)):
        if factor<=1:
            continue
        try:
            enlarged=cv2.resize(image,(round(w*factor),round(h*factor)),interpolation=cv2.INTER_LINEAR)
            eh,ew=enlarged.shape[:2]
            for angle in dict.fromkeys(rotations):
                current=rotate_image(enlarged,angle)
                rows=f.nms(f.raw_a(a,current),.3)
                for p in rows[rows[:,4]>=.5]:
                    raw_box=inverse_bbox(p[:4],angle,ew,eh)
                    box=clip_bbox(*[v*(w/ew if i%2==0 else h/eh) for i,v in enumerate(raw_box)],w,h)
                    if min(box[2]-box[0],box[3]-box[1])<=0 or max(box[2]-box[0],box[3]-box[1])>48:
                        continue
                    regions.append(dict(category='face',bbox=box,confidence=float(p[4]),
                        detector_sources=[dict(source='A',score=float(p[4]),rotation_degrees=angle,
                                               scale=factor,bbox=list(box))]))
        except Exception as exc:
            if not allocation_failure(exc):
                raise
    return regions
