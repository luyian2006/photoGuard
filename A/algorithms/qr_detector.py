"""Frozen QR V2 evaluator; no decoding; explicit rectangle fallback."""
import time
from functools import lru_cache
from .model_config import model_path,validate_image
from .regions import clip_bbox
from .deduplication import merge_duplicate_regions, POLICY
from .cpu_runtime import configure_opencv, configure_torch
DETECTOR_NAME='YOLOv8n V2 .025; geometry-union-v2; bbox fallback'
NMS=dict(imgsz=640,batch=1,iou=.70,max_det=300,agnostic_nms=False,classes=[0],half=False)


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
def detect_qr_codes(image,diagnostics=None):
    validate_image(image)
    configure_opencv()
    start=time.perf_counter();model=_load(model_path('qr'))
    data=model.predict(source=image,**NMS,conf=.001,device='cpu',verbose=False,save=False)[0].boxes.data.detach().cpu().numpy()
    h,w=image.shape[:2];regions=[]
    for x1,y1,x2,y2,score,category in data:
        if score<.025: continue
        bbox=clip_bbox(x1,y1,x2,y2,w,h)
        if bbox[2]<=bbox[0] or bbox[3]<=bbox[1]:continue
        regions.append(dict(category='qr',bbox=bbox,confidence=None,corners=[],geometry='bbox_fallback',source='full_image',sources=[dict(source='full_image',window=[0,0,w,h])]))
    raw_count = len(regions)
    anchors=structural_anchors(image) if raw_count>1 else []
    regions = merge_duplicate_regions(regions,qr_structural_anchors=anchors)
    if diagnostics is not None:diagnostics.update(detector=DETECTOR_NAME,total_ms=(time.perf_counter()-start)*1000,rectangle_fallback=True,postprocessing=POLICY,candidates_before_merge=raw_count,candidates_after_merge=len(regions),structural_anchor_boxes=anchors)
    return regions
