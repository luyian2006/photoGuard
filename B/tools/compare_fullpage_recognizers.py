"""Paired whole-page FUNSD OCR: common mobile detector, mobile vs server recognizer."""
import argparse
from functools import partial
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from photoguard_b.evaluation import analyze, ratios
from photoguard_b.ocr import TextDetector
from experiment_runner import reserve_output, sha256, write_json, provenance
from ocr_worker import ProcessDetector


def worker(connection, rec_name, rec_dir):
    try:
        os.environ.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK', 'True')
        os.environ.setdefault('PADDLE_PDX_CACHE_HOME', str(ROOT / 'models' / 'paddlex'))
        from paddleocr import PaddleOCR
        start = time.perf_counter()
        detector = TextDetector.__new__(TextDetector)
        detector.engine = PaddleOCR(
            text_detection_model_name='PP-OCRv5_mobile_det',
            text_detection_model_dir=str(ROOT / 'models/paddlex/official_models/PP-OCRv5_mobile_det'),
            text_recognition_model_name=rec_name, text_recognition_model_dir=rec_dir,
            use_doc_orientation_classify=False, use_doc_unwarping=False,
            use_textline_orientation=False, device='cpu', enable_mkldnn=False, cpu_threads=4)
        connection.send(('ready', time.perf_counter() - start))
        while True:
            image = connection.recv()
            try:
                connection.send(('ok', detector.detect(image)))
            except Exception as exc:
                connection.send(('error', {'type': type(exc).__name__, 'message': str(exc)}))
    except (EOFError, BrokenPipeError):
        pass
    except Exception as exc:
        try:
            connection.send(('error', {'type': type(exc).__name__, 'message': str(exc)}))
        except (EOFError, BrokenPipeError):
            pass
    finally:
        connection.close()


def run(forms, server, output):
    forms, server = forms.resolve(), server.resolve()
    source = json.loads((forms / 'report.json').read_text(encoding='utf-8'))
    selection = source['images']
    # Verify all inputs before reserving the destination or running inference.
    for item in selection:
        for path, expected in ((forms / item['image'], item['image_sha256']),
                               (forms / 'upstream_annotations' / (item['id'] + '.json'), item['annotation_sha256'])):
            if sha256(path) != expected:
                raise ValueError(f'Input hash mismatch: {path}')
    models = {'mobile': ('PP-OCRv5_mobile_rec', ROOT / 'models/paddlex/official_models/PP-OCRv5_mobile_rec'),
              'server_rec': ('PP-OCRv5_server_rec', server)}
    det = ROOT / 'models/paddlex/official_models/PP-OCRv5_mobile_det'
    for path in (det, *(v[1] for v in models.values())):
        if not (path / 'inference.pdiparams').is_file():
            raise FileNotFoundError(path)
    dest = reserve_output(output)
    report = {'status': 'running', 'source_report_sha256': sha256(forms / 'report.json'),
              'images': selection, 'provenance': provenance(), 'results': {},
              'model_hashes': {str(p): {f.name: sha256(f) for f in sorted(p.iterdir()) if f.is_file()}
                               for p in (det, *(v[1] for v in models.values()))},
              'limitations': 'Same full images and labels; common mobile detection, recognizer only differs. '
              'Small label-selected English FUNSD subset; not privacy truth or full server-detector comparison. '
              'Granularity and possible training overlap affect metrics. First timing includes startup.'}
    write_json(dest / 'report.json', report)
    for tag, (name, directory) in models.items():
        detector = ProcessDetector(timeout=120, startup_timeout=180,
                                   worker_target=partial(worker, rec_name=name, rec_dir=str(directory)))
        rows = []
        try:
            for item in selection:
                doc = json.loads((forms / 'upstream_annotations' / (item['id'] + '.json')).read_text(encoding='utf-8'))
                truth = []
                for region in doc['form']:
                    x1, y1, x2, y2 = region['box']
                    if x2 > x1 and y2 > y1 and region.get('text', '').strip():
                        truth.append({'id': str(region['id']), 'text': region['text'], 'category': 'uncertain',
                                      'polygon': [[x1,y1],[x2,y1],[x2,y2],[x1,y2]], 'ignore': False})
                start = time.perf_counter()
                try:
                    with Image.open(forms / item['image']) as image:
                        bgr = np.asarray(image.convert('RGB'))[:, :, ::-1].copy()
                    pred = detector.detect(bgr)
                    status, failure = 'ok', None
                except Exception as exc:
                    pred, status = [], 'failed'
                    failure = {'type': type(exc).__name__, 'message': str(exc)}
                analysis = analyze(truth, pred, sensitive_enabled=False)
                prediction = dest / 'predictions' / tag / (item['id'] + '.json')
                write_json(prediction, {'status': status, 'failure': failure, 'regions': pred})
                rows.append({'id': item['id'], 'status': status, 'failure': failure,
                             'seconds': time.perf_counter()-start, 'prediction_sha256': sha256(prediction),
                             'truth_regions': len(truth), 'ocr_detection': analysis['ocr_detection'],
                             'recognition': analysis['recognition']})
                report['results'][tag] = {'status': 'running', 'rows': rows}
                write_json(dest / 'report.json', report)
                print(tag, item['id'], status, flush=True)
        finally:
            detector.close()
        tp = sum(r['ocr_detection']['tp'] for r in rows)
        fp = sum(r['ocr_detection']['fp'] for r in rows)
        fn = sum(r['ocr_detection']['fn'] for r in rows)
        chars = sum(r['recognition']['normalized_characters'] for r in rows)
        total = sum(r['truth_regions'] for r in rows)
        exact = sum(r['recognition']['normalized_exact'] for r in rows)
        report['results'][tag].update(status='completed', failed=sum(r['status'] != 'ok' for r in rows),
            detection=ratios(tp, fp, fn), joint_correct=exact, truth_regions=total,
            joint_success=exact / total if total else None,
            matched_cer=sum(r['recognition']['normalized_edits'] for r in rows) / chars if chars else None,
            worker_events=detector.events)
        write_json(dest / 'report.json', report)
    report['status'] = 'completed_with_failures' if any(v['failed'] for v in report['results'].values()) else 'completed'
    write_json(dest / 'report.json', report)
    print(json.dumps({k: {x: v[x] for x in ('failed','detection','joint_correct','truth_regions','joint_success','matched_cer')}
                      for k, v in report['results'].items()}), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--forms', type=Path, required=True)
    p.add_argument('--server', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    run(a.forms, a.server, a.output)
