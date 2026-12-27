"""Compare QR text false positives and recall using local, reviewable evidence."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'outputs/qr_text_guard'


def cases():
    evidence = ROOT / 'outputs/c_feedback/evidence'
    manifest = json.loads((evidence/'review/manifest.json').read_text(encoding='utf-8'))
    for row in manifest:
        yield row['n'], evidence/'review'/row['images'][0], row
    for index in range(5):
        yield f'R{index+1:02d}', evidence/'scenes'/f'scene_{index*5:02d}.jpg', None
    for name in ('form', 'advertisement'):
        path = OUTPUT/'inputs'/f'{name}.png'
        if path.exists():
            yield name, path, dict(w=1, h=1, gt=[])
    for name in ('qr', 'multi_small_edge_occluded', 'qr_fullframe_failure', 'mixed', 'blank'):
        yield f'example_{name}', ROOT/'examples'/f'{name}.png', None
    fixtures = OUTPUT/'fixtures/manifest.json'
    if fixtures.exists():
        for row in json.loads(fixtures.read_text(encoding='utf-8')):
            yield row['n'], Path(row['path']), row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', required=True)
    parser.add_argument('--cases', nargs='*')
    args = parser.parse_args()
    from tools.low_cpu import limit_process
    limit_process()
    import numpy as np
    from algorithms.image_io import read_image, save_image
    from algorithms.qr_detector import detect_qr_codes
    from algorithms.regions import assign_ids
    from algorithms.visualization import draw_regions
    destination = OUTPUT/args.version
    destination.mkdir(parents=True, exist_ok=True)
    for name, path, row in cases():
        if args.cases and name not in args.cases:
            continue
        target = destination/f'{name}.json'
        if target.exists():
            continue
        image = read_image(path)
        if name == 'example_qr':
            low = np.rint(120 + image.astype(np.float32)*.08).astype(np.uint8)
            # A separate case retains the low-contrast rescue regression.
            diag = {}
            codes = detect_qr_codes(low, diag)
            (destination/'low_contrast.json').write_text(json.dumps(dict(
                name='low_contrast', regions=codes, diagnostics=diag), indent=2), encoding='utf-8')
        h, w = image.shape[:2]
        gt = [(c, [v*(w/row['w'] if i%2==0 else h/row['h']) for i,v in enumerate(b)])
              for c,b in row['gt'] if c=='qr'] if row else []
        diag = {}
        codes = detect_qr_codes(image, diag)
        record = dict(name=name, input=str(path), shape=[h,w], gt=gt,
                      labeled=row is not None, regions=codes, diagnostics=diag)
        target.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        save_image(destination/f'{name}.png',draw_regions(image,assign_ids(codes,'Q')))
        print(name, 'QR', len(codes), flush=True)


if __name__ == '__main__':
    main()
