"""Actual model inference on a 12.6MP input, sequentially on one CPU."""
import json
from pathlib import Path
import time


def main():
    from tools.low_cpu import limit_process
    limit_process()
    import onnxruntime as ort
    ort.set_default_logger_severity(3)
    import cv2
    import numpy as np
    import psutil
    from algorithms.image_io import read_image
    from algorithms.face_detector import detect_faces
    from algorithms.qr_detector import detect_qr_codes
    from algorithms.model_config import model_path
    image=np.full((3072,4096,3),245,np.uint8)
    sample=read_image('examples/mixed.png')
    h,w=sample.shape[:2]
    scale=2000/max(h,w)
    sample=cv2.resize(sample,(round(w*scale),round(h*scale)))
    h,w=sample.shape[:2]
    image[700:700+h,1000:1000+w]=sample
    started=time.perf_counter()
    faces=detect_faces(image,model_path('yunet'))
    diagnostics={}
    codes=detect_qr_codes(image,diagnostics)
    elapsed=time.perf_counter()-started
    regions=faces+codes
    coordinates_valid=all(0<=r['bbox'][0]<r['bbox'][2]<=4096
                          and 0<=r['bbox'][1]<r['bbox'][3]<=3072 for r in regions)
    memory=psutil.Process().memory_info()
    report=dict(shape=list(image.shape),input_megapixels=4096*3072/1e6,
                faces=len(faces),qr=len(codes),regions=regions,
                seconds=round(elapsed,2),coordinates_valid=coordinates_valid,
                peak_working_set_mb=getattr(memory,'peak_wset',memory.rss)/1024**2,
                qr_diagnostics=diagnostics,
                passed=coordinates_valid and bool(faces) and bool(codes),
                limitation='One generated large input; not the original C allocation-failure file. Peak is process-wide, includes model loading.')
    output=Path('outputs/c_feedback/large_image.json')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='regions'},indent=2),flush=True)
    if not report['passed']:
        raise SystemExit('Large-image smoke failed')


if __name__=='__main__':
    main()
