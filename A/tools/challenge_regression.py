"""Replay a local cases.json challenge bundle; never copy its input photos."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from unittest.mock import patch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cases', nargs='*')
    args = parser.parse_args()
    digest=hashlib.sha256()
    for path in sorted((Path(__file__).resolve().parents[1]/'algorithms').glob('*.py')):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    signature=digest.hexdigest()
    from algorithms.image_io import read_image
    from algorithms import face_detector as face
    from algorithms.qr_detector import detect_qr_codes
    import onnxruntime as ort
    ort.set_default_logger_severity(3)
    args.output.mkdir(parents=True, exist_ok=True)
    cases = json.loads((args.bundle/'cases.json').read_text(encoding='utf-8-sig'))
    for case in cases:
        name = case['n']
        if args.cases and name not in args.cases:
            continue
        destination = args.output/f'{name}.json'
        if destination.exists():
            cached=json.loads(destination.read_text(encoding='utf-8'))
            if cached.get('algorithm_sha256')!=signature:
                raise RuntimeError(f'{destination} uses different code; choose a fresh --output directory')
            continue
        image = read_image(args.bundle/'input'/Path(case['path']).name)
        start = time.perf_counter()
        diagnostics = {}
        candidates = {}
        if name.startswith('F'):
            original = face.reliable_face
            def audit(region):
                accepted = original(region)
                candidates[tuple(region['bbox'])] = dict(region, accepted=accepted)
                return accepted
            with patch.object(face, 'reliable_face', side_effect=audit):
                regions = face.detect_faces(image, None)
            diagnostics['candidate_audit'] = list(candidates.values())
        else:
            regions = detect_qr_codes(image, diagnostics)
        record = dict(name=name, scene=case['cat'], shape=list(image.shape[:2]),
                      algorithm_sha256=signature,
                      seconds=time.perf_counter()-start, regions=regions,
                      diagnostics=diagnostics)
        destination.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
        print(name, len(regions), round(record['seconds'], 2), flush=True)


if __name__ == '__main__':
    main()
