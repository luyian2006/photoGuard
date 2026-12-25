"""Re-test supplied C report thumbnails; GT is scaled to actual thumbnail size."""
import argparse
import json
from pathlib import Path
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='outputs/c_feedback/baseline')
    parser.add_argument('--cases', nargs='*')
    parser.add_argument('--mode', choices=['face', 'qr', 'both'], default='both')
    parser.add_argument('--force', action='store_true',help='Replace selected regression records')
    parser.add_argument('--reuse-other',action='store_true',help='Retain previously tested other detector when retesting one component')
    args = parser.parse_args()
    from tools.low_cpu import limit_process
    limit_process()
    import onnxruntime as ort
    ort.set_default_logger_severity(3)
    import numpy as np
    from algorithms.image_io import read_image, save_image
    from algorithms.face_detector import detect_faces
    from algorithms.qr_detector import detect_qr_codes
    from algorithms.model_config import model_path
    from algorithms.regions import assign_ids
    from algorithms.visualization import draw_regions
    evidence = Path('outputs/c_feedback/evidence')
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    cases = json.loads((evidence/'review/manifest.json').read_text(encoding='utf-8'))
    for index in range(5):
        cases.append(dict(n=f'R{index+1:02d}', images=[f'scene_{index*5:02d}.jpg'], gt=[], real_scene=True))
    for case in cases:
        name = case['n']
        if args.cases and name not in args.cases:
            continue
        destination = output / f'{name}.json'
        if destination.exists() and not args.force:
            continue
        previous=json.loads(destination.read_text(encoding='utf-8')) if destination.exists() and args.reuse_other else None
        image = read_image(evidence / ('scenes' if case.get('real_scene') else 'review') / case['images'][0])
        h,w = image.shape[:2]
        gt = [(c, [x*w/case['w'] if i%2==0 else x*h/case['h'] for i,x in enumerate(b)])
              for c,b in case['gt'] if c in {'face','qr'}]
        started = time.perf_counter()
        faces = detect_faces(image, model_path('yunet')) if args.mode in {'face','both'} else []
        diagnostics = {}
        codes = detect_qr_codes(image, diagnostics) if args.mode in {'qr','both'} else []
        if previous and args.mode=='qr':
            faces=[r for r in previous['regions'] if r['category']=='face']
        if previous and args.mode=='face':
            codes=[r for r in previous['regions'] if r['category']=='qr']
            diagnostics=previous['qr_diagnostics']
        regions = assign_ids(faces,'F') + assign_ids(codes,'Q')
        record = dict(name=name, image=[w,h], gt=gt, regions=regions,
                      seconds=round(time.perf_counter()-started,2), qr_diagnostics=diagnostics,
                      evidence='embedded JPEG thumbnail; not original input')
        if previous:
            record['component_retested']=args.mode
            record['previous_total_seconds']=previous['seconds']
        destination.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        save_image(output/f'{name}.png',draw_regions(image,regions))
        print(name, 'face',len(faces),'qr',len(codes),'seconds',record['seconds'],flush=True)


if __name__ == '__main__':
    main()
