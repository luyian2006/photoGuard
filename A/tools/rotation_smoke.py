"""Bounded real-model check: two synthetic views by default, no training/service."""
import argparse
import json
from pathlib import Path
import time


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--angles',nargs='+',type=int,choices=(0,90,180,270),default=[0,90])
    args=parser.parse_args()
    # Apply the hard one-core bound before loading any numeric/model libraries.
    from tools.low_cpu import limit_process
    limit_process()
    import cv2
    from algorithms.image_io import read_image,save_image
    from algorithms.rotation import rotate_image
    from algorithms.face_detector import detect_faces
    from algorithms.qr_detector import detect_qr_codes
    from algorithms.model_config import model_path
    from algorithms.regions import assign_ids
    from algorithms.visualization import draw_regions
    from tools.run_outputs import create_run_dir
    root=Path(__file__).resolve().parents[1]
    output=create_run_dir('rotation_smoke')
    image=read_image(root/'examples/mixed.png')
    report=[]
    for angle in dict.fromkeys(args.angles):
        started=time.perf_counter(); view=rotate_image(image,angle)
        faces=detect_faces(view,model_path('yunet'))
        diagnostics={}; codes=detect_qr_codes(view,diagnostics)
        record=dict(angle_clockwise=angle,faces=len(faces),qr=len(codes),
                    qr_diagnostics=diagnostics,seconds=round(time.perf_counter()-started,2))
        report.append(record)
        save_image(output/f'preview_{angle}.png',draw_regions(view,assign_ids(faces,'F')+assign_ids(codes,'Q')))
        print(json.dumps(record),flush=True)
    import torch
    record=dict(cases=report,opencv_threads=cv2.getNumThreads(),torch_threads=torch.get_num_threads(),
                expected='one synthetic face and one QR in every requested view',
                passed=all(r['faces']==1 and r['qr']==1 for r in report))
    (output/'report.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(f'Report: {output}',flush=True)
    if not record['passed']:
        raise SystemExit('Smoke check failed; inspect report and preview images')


if __name__=='__main__':
    main()
