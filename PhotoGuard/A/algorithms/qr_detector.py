"""QR V2 with bounded multiview/contrast/structure rescue; never decode payloads."""
import time
import threading
from functools import lru_cache
from .model_config import model_path,validate_image
from .regions import clip_bbox
from .deduplication import merge_duplicate_regions, POLICY
from .cpu_runtime import configure_opencv, configure_torch
from .inference_limits import bounded_image, local_windows, allocation_failure
from .rotation import rotate_image, inverse_bbox
from .qr_evidence import candidate_evidence
from .qr_geometry import finder_anchors
DETECTOR_NAME='YOLOv8n V2 .025 + projective finder rescue + qr-text-evidence-v2; geometry-union-v4'
NMS=dict(imgsz=640,batch=1,iou=.70,max_det=300,agnostic_nms=False,classes=[0],half=False)
_INFERENCE_LOCK = threading.RLock()


def structural_anchors(image):
    """Only detect QR geometry; never decode payloads or introduce new targets."""
    import cv2
    import numpy as np
    try:
        found,points=cv2.QRCodeDetector().detectMulti(image)
    except cv2.error:
        return []
    if not found or points is None:
        return []
    h,w=image.shape[:2]; boxes=[]
    for corners in points:
        if corners.shape!=(4,2) or not np.isfinite(corners).all():
            continue
        box=clip_bbox(*corners.min(axis=0),*corners.max(axis=0),w,h)
        if box[2]>box[0] and box[3]>box[1] and box not in boxes:
            boxes.append(box)
    return boxes
@lru_cache(maxsize=2)
def _load(path):
    import os,tempfile
    from pathlib import Path
    config=Path(os.environ.get('YOLO_CONFIG_DIR',str(Path(tempfile.gettempdir())/'photoguard-yolo')))
    config.mkdir(parents=True,exist_ok=True)
    os.environ.update(YOLO_CONFIG_DIR=str(config),YOLO_OFFLINE='true',YOLO_AUTOINSTALL='false')
    import torch
    from ultralytics import YOLO
    configure_torch()
    try:
        model=YOLO(str(path),task='detect')
        if model.task!='detect' or dict(model.names)!={0:'QRCode'}: raise ValueError('Expected single-class QRCode model')
        return model
    except Exception as exc: raise ValueError(f'Cannot load QR V2 model: {exc}') from exc
def _contrast(image):
    import cv2
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.createCLAHE(clipLimit=3., tileGridSize=(8,8)).apply(gray)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def _cover_fragment(box, width, height, margin_ratio=.06):
    """Cover both possible missing edges of a cropped square QR projection.

    With no visible third finder, the missing side is ambiguous. Preserve both
    hypotheses, rather than centering a square and leaving half an edge exposed.
    This is deliberately a larger rectangular privacy region, not a recovered
    perspective quadrilateral.
    """
    x1,y1,x2,y2 = box
    bw,bh = x2-x1,y2-y1
    if min(bw,bh) <= 0:
        return box
    if 1.10 < bw/bh <= 2.5:
        y1 -= bw-bh
        y2 += bw-bh
    elif 1.10 < bh/bw <= 2.5:
        x1 -= bh-bw
        x2 += bh-bw
    margin = max(2, margin_ratio*max(bw,bh))
    return clip_bbox(x1-margin,y1-margin,x2+margin,y2+margin,width,height)


def _predict(model, image):
    """Bounded retry; do not hide invalid models or unrelated inference errors."""
    retries=0
    try:
        data=model.predict(source=image,**NMS,conf=.001,device='cpu',verbose=False,save=False)[0].boxes.data.detach().cpu().numpy()
    except Exception as exc:
        if not allocation_failure(exc):
            raise
        retries=1
        small=bounded_image(image,640)
        data=model.predict(source=small,**dict(NMS,imgsz=320),conf=.001,device='cpu',verbose=False,save=False)[0].boxes.data.detach().cpu().numpy()
        data[:,:4] *= [image.shape[1]/small.shape[1],image.shape[0]/small.shape[0]]*2
    return data,retries


def detect_qr_codes(image,diagnostics=None):
    # Ultralytics predictors have mutable per-call state. Serialize shared use.
    with _INFERENCE_LOCK:
        return _detect_qr_codes(image, diagnostics)


def _detect_qr_codes(image,diagnostics=None):
    validate_image(image)
    configure_opencv()
    start=time.perf_counter();model=_load(model_path('qr'))
    h,w=image.shape[:2];regions=[]
    anchors=[]; passes=0; retries=0
    # Independent full-code geometry can create candidates even when YOLO sees
    # no code, or only sees fragments of a high-version code. No payload decode.
    for bbox in finder_anchors(image):
        anchors.append(bbox)
        regions.append(dict(category='qr',bbox=bbox,confidence=None,corners=[],
            geometry='bbox_fallback',source='full_image',
            sources=[dict(source='full_image',window=[0,0,w,h],method='finder_triplet')]))
    # Crop original pixels before resizing. Every model/OpenCV call is bounded;
    # no full-resolution float blob or rotated original is materialized.
    windows = [[0,0,w,h]] + local_windows(w,h,side=max(384,round(min(w,h)*.8)))
    for index, window in enumerate(windows):
        x,y,x2,y2 = window
        crop=image[y:y2,x:x2]
        view=bounded_image(crop,1280 if index==0 else 960)
        sx,sy=(x2-x)/view.shape[1],(y2-y)/view.shape[0]
        source='full_image' if index==0 else 'local_crop'
        for enhanced in (False,True):
            current=_contrast(view) if enhanced else view
            for angle in ((0,90,180,270) if index==0 and not enhanced else (0,)):
                data, retried=_predict(model,rotate_image(current,angle))
                retries+=retried
                passes+=1
                for x1,y1,bx2,by2,score,category in data:
                    if score<.025: continue
                    x1,y1,bx2,by2=inverse_bbox([x1,y1,bx2,by2],angle,view.shape[1],view.shape[0])
                    # A rescue view must see context around the whole proposal.
                    # Crop/image-border fragments are unreliable (e.g. grass or
                    # watermarks cut by a tile); the original full pass remains
                    # available for genuine codes at the input boundary.
                    if (index>0 or enhanced or angle!=0) and (
                            x1<=1 or y1<=1 or bx2>=view.shape[1]-1 or by2>=view.shape[0]-1):
                        continue
                    bbox=clip_bbox(x+x1*sx,y+y1*sy,x+bx2*sx,y+by2*sy,w,h)
                    if bbox[2]<=bbox[0] or bbox[3]<=bbox[1]:continue
                    regions.append(dict(category='qr',bbox=bbox,confidence=None,corners=[],geometry='bbox_fallback',source=source,
                                        sources=[dict(source=source,window=window,contrast_enhanced=enhanced,rotation_degrees=angle,score=float(score))]))
            # Structural detection may introduce a new target, using all three
            # finder patterns. It never decodes the QR payload.
            for box in structural_anchors(current):
                bbox=clip_bbox(x+box[0]*sx,y+box[1]*sy,x+box[2]*sx,y+box[3]*sy,w,h)
                if bbox not in anchors:
                    anchors.append(bbox)
                    regions.append(dict(category='qr',bbox=bbox,confidence=None,corners=[],geometry='bbox_fallback',source=source,
                                        sources=[dict(source=source,window=window,method='opencv_structure',contrast_enhanced=enhanced)]))
    raw_count = len(regions)
    anchors=[r['bbox'] for r in merge_duplicate_regions([
        dict(category='qr',bbox=b,confidence=None,corners=[]) for b in anchors])]
    regions = merge_duplicate_regions(regions,qr_structural_anchors=anchors)
    # A full code may only emerge as the union of several partial predictions.
    # Resolve those group envelopes once; distinct structural anchors still
    # protect separate codes. Face grouping remains a single fixed-anchor pass.
    regions = merge_duplicate_regions(regions,qr_structural_anchors=anchors)
    # Audit before compensation: a weak text proposal must not become a large
    # redaction rectangle. View agreement alone is correlated model evidence.
    audited=[]; accepted=[]
    for region in regions:
        evidence=candidate_evidence(image,region)
        audited.append(dict(bbox=list(region['bbox']),**evidence))
        if evidence['accepted']:
            region['qr_evidence']=evidence
            accepted.append(region)
    regions=accepted
    # Expand only after grouping, so compensation never links two neighbors.
    for region in regions:
        before=region['bbox']
        trusted=any(s.get('method') in ('opencv_structure','finder_triplet') or
                    (s.get('source')=='full_image' and not s.get('contrast_enhanced') and s.get('rotation_degrees',0)==0)
                    for s in region.get('sources',[]))
        margin_ratio=.06 if trusted else .12
        complete=any(s.get('method')=='finder_triplet' for s in region.get('sources',[]))
        if complete:
            margin=max(2,margin_ratio*max(before[2]-before[0],before[3]-before[1]))
            region['bbox']=clip_bbox(before[0]-margin,before[1]-margin,before[2]+margin,before[3]+margin,w,h)
        else:
            region['bbox']=_cover_fragment(before,w,h,margin_ratio)
        region['coverage_compensation']=dict(original_bbox=before,
            policy='structural-envelope+margin' if complete else 'square-edge-hypotheses+margin',margin_ratio=margin_ratio)
    if diagnostics is not None:diagnostics.update(detector=DETECTOR_NAME,total_ms=(time.perf_counter()-start)*1000,rectangle_fallback=True,postprocessing=POLICY,candidates_before_merge=raw_count,candidates_after_merge=len(audited),candidates_after_evidence=len(regions),candidates_rejected=len(audited)-len(regions),candidate_audit=audited,structural_anchor_boxes=anchors,windows=len(windows),inference_passes=passes,allocation_retries=retries,max_model_side=1280)
    return regions
