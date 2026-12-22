"""Replayable isolated OCR experiments. Dataset files are read-only inputs."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import random
import subprocess
import sys
import time
from datetime import datetime, timezone

import cv2
import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parents[1]
RUNS = WORKSPACE / 'OCR_Privacy_B/experiments/runs'
PARAMETERS = {
    'raw': {'steps': []},
    'gray3': {'steps': ['gray', 'three_channels']},
    'clahe3': {'steps': ['gray', 'CLAHE', 'three_channels'], 'clip_limit': 2.0, 'tile_grid': [8, 8]},
    'otsu3': {'steps': ['gray', 'Otsu', 'three_channels']},
    'clahe_otsu3': {'steps': ['gray', 'CLAHE', 'Otsu', 'three_channels'], 'clip_limit': 2.0, 'tile_grid': [8, 8]},
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def reserve_output(path):
    destination, allowed = Path(path).resolve(), RUNS.resolve()
    if (allowed.parent != (WORKSPACE / 'OCR_Privacy_B/experiments').resolve()
            or destination.parent != allowed):
        raise ValueError('Output must be a new directory beneath OCR_Privacy_B/experiments/runs')
    destination.mkdir(parents=True, exist_ok=False)
    return destination


def preprocess(bgr, name):
    if name not in PARAMETERS:
        raise ValueError('Unknown variant: ' + name)
    if name == 'raw':
        return bgr.copy()
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    if name in ('clahe3', 'clahe_otsu3'):
        gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    if name in ('otsu3', 'clahe_otsu3'):
        gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def snapshot_inputs(data, split, ids=None):
    data = Path(data).resolve()
    snapshot_path = data.parent / 'snapshot.json'
    snapshot = json.loads(snapshot_path.read_text(encoding='utf-8'))
    if snapshot.get('valid') is not True:
        raise ValueError('A valid frozen snapshot is required')
    inventory = snapshot['file_hashes']
    if 'manifest.json' not in inventory:
        raise ValueError('Snapshot must hash its manifest')
    for relative, expected in inventory.items():
        target = (data / relative.replace('\\', '/')).resolve()
        if not target.is_relative_to(data) or sha256(target) != expected:
            raise ValueError('Snapshot inventory mismatch: ' + relative)
    manifest = json.loads((data / 'manifest.json').read_text(encoding='utf-8'))
    selected = [e for e in manifest['images'] if e['split'] == split and (not ids or e['id'] in ids)]
    if not selected or (ids and set(ids) != {e['id'] for e in selected}):
        raise ValueError('Requested IDs must exist in the selected split')
    if len({e['id'] for e in selected}) != len(selected):
        raise ValueError('Duplicate image ID')
    for entry in selected:
        if Path(entry['id']).name != entry['id'] or entry['id'] in ('.', '..'):
            raise ValueError('Unsafe image ID')
        image = (data / entry['image']).resolve()
        if not image.is_relative_to(data) or sha256(image) != entry['sha256']:
            raise ValueError('Image hash mismatch: ' + entry['id'])
    return selected, {'data': str(data), 'snapshot_sha256': sha256(snapshot_path),
                      'manifest_sha256': sha256(data / 'manifest.json'), 'split': split}


def provenance():
    from photoguard_b import ocr, rules
    if not Path(ocr.__file__).resolve().is_relative_to(ROOT) or not Path(rules.__file__).resolve().is_relative_to(ROOT):
        raise RuntimeError('Unexpected photoguard_b import root; run from team B')
    versions = {}
    for name in ('paddlepaddle', 'paddleocr', 'paddlex', 'numpy', 'opencv-contrib-python', 'Pillow'):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    def git(*args):
        result = subprocess.run(['git', '-C', str(ROOT), *args], capture_output=True, text=True)
        return result.stdout.strip() if result.returncode == 0 else None
    models = ROOT / 'models/paddlex/official_models'
    model_files = {}
    model_paths = {}
    for name in ('PP-OCRv5_mobile_det', 'PP-OCRv5_mobile_rec'):
        directory = (models / name).resolve()
        if not (directory / 'inference.pdiparams').is_file():
            raise FileNotFoundError('Missing local model: ' + str(directory))
        model_paths[name] = str(directory)
        for path in sorted(directory.rglob('*')):
            if path.is_file():
                model_files[name + '/' + path.relative_to(directory).as_posix()] = sha256(path)
    return {'versions': versions, 'python': sys.version, 'executable': sys.executable,
            'git_head': git('rev-parse', 'HEAD'), 'git_status': git('status', '--short'),
            'module': str(Path(ocr.__file__).resolve()), 'rule_version': rules.RULE_VERSION,
            'code_sha256': {str(p.relative_to(ROOT)): sha256(p) for p in
                            (Path(__file__).resolve(), ROOT / 'tools/ocr_ablation.py', ROOT / 'tools/ocr_worker.py', Path(ocr.__file__), Path(rules.__file__))},
            'models_sha256': model_files, 'model_paths': model_paths,
            'device': 'cpu', 'cpu_threads': 4, 'enable_mkldnn': False, 'student_pattern': None}


def run(input_path, output_dir, *, data=None, split='dev', ids=None,
        names=None, warmup=1, repeats=3, seed=20261220, detector_factory=None,
        timeout=120, startup_timeout=180):
    names = list(PARAMETERS) if names is None else list(names)
    if not names or len(set(names)) != len(names) or any(n not in PARAMETERS for n in names):
        raise ValueError('Choose unique known variants')
    if warmup < 0 or repeats < 1 or timeout <= 0 or startup_timeout <= 0:
        raise ValueError('warmup >= 0 and repeats >= 1 required')
    if (input_path is None) == (data is None):
        raise ValueError('Supply exactly one of input or frozen data')
    if data is not None:
        entries, origin = snapshot_inputs(data, split, ids)
        data = Path(data).resolve()
        paths = {e['id']: data / e['image'] for e in entries}
    else:
        source = Path(input_path).resolve()
        entries = [{'id': 'single_image', 'sha256': sha256(source), 'split': 'unassigned'}]
        paths, origin = {'single_image': source}, {'input': str(source)}
    destination = reserve_output(output_dir)
    report = {'schema_version': 3, 'status': 'running', 'created_at': datetime.now(timezone.utc).isoformat(),
              'origin': origin, 'variants': names,
              'parameters': {n: PARAMETERS[n] for n in names}, 'warmup_per_image_variant': warmup,
              'repeats': repeats, 'seed': seed, 'prediction_selection': 'first measured repeat, never best-of',
              'timeout_seconds': timeout, 'startup_timeout_seconds': startup_timeout,
              'timing_scope': 'preprocess + detect/rules IPC wall time; lazy worker load included on first call/restart; excludes decode and disk serialization',
              'records': [], 'warning': 'Local OCR text; no accuracy or speed improvement claim.'}
    report_path = destination / 'report.json'
    write_json(report_path, report)
    detector = None
    try:
        report['provenance'] = provenance()
        report['phase'] = 'model_loading'
        write_json(report_path, report)
        if detector_factory is None:
            from ocr_worker import ProcessDetector
            detector_factory = lambda: ProcessDetector(timeout=timeout, startup_timeout=startup_timeout)
        detector = detector_factory()
        report['detector_load_seconds'] = detector.load_seconds
        write_json(report_path, report)
        rng = random.Random(seed)
        for entry in entries:
            image_id = entry['id']
            try:
                with Image.open(paths[image_id]) as raw:
                    image = ImageOps.exif_transpose(raw).convert('RGB')
                if data and (image.width, image.height) != (entry['width'], entry['height']):
                    raise ValueError('EXIF-corrected dimensions differ from manifest')
                bgr = np.asarray(image)[:, :, ::-1].copy()
                decode_error = None
            except Exception as exc:
                decode_error = {'stage': 'decode', 'type': type(exc).__name__, 'message': str(exc)}
                bgr = None
            warm_errors = {}
            for name in names:
                if decode_error:
                    warm_errors[name] = decode_error
                    continue
                try:
                    report['phase'] = {'stage': 'warmup', 'image_id': image_id, 'variant': name}
                    write_json(report_path, report)
                    for _ in range(warmup):
                        detector.detect(preprocess(bgr, name))
                except Exception as exc:
                    warm_errors[name] = {'stage': 'warmup', 'type': type(exc).__name__, 'message': str(exc)}
            for repeat in range(repeats):
                order = names.copy()
                rng.shuffle(order)
                for position, name in enumerate(order):
                    report['phase'] = {'stage': 'measure', 'image_id': image_id, 'variant': name, 'repeat': repeat}
                    write_json(report_path, report)
                    record = {'image_id': image_id, 'variant': name, 'repeat': repeat,
                              'position': position, 'status': 'failed'}
                    prediction = {'image_id': image_id, 'image_sha256': entry['sha256'],
                                  'regions': [], 'seconds': None, 'status': 'failed'}
                    if not decode_error:
                        prediction['image'] = {'width': image.width, 'height': image.height,
                                               'coordinates': 'EXIF-corrected original pixels'}
                    try:
                        if name in warm_errors:
                            record['failure'] = warm_errors[name]
                        else:
                            start = time.perf_counter()
                            processed = preprocess(bgr, name)
                            after_preprocess = time.perf_counter()
                            regions = detector.detect(processed)
                            end = time.perf_counter()
                            prediction.update(regions=regions, seconds=end-after_preprocess, status='ok')
                            record.update(status='ok', preprocess_seconds=after_preprocess-start,
                                          inference_seconds=end-after_preprocess, total_seconds=end-start,
                                          region_count=len(regions))
                    except Exception as exc:
                        record['failure'] = {'stage': 'preprocess_or_inference', 'type': type(exc).__name__, 'message': str(exc)}
                    if record['status'] == 'failed':
                        prediction['failure'] = record.get('failure', {'stage': 'unknown'})
                    prediction.update(variant=name, repeat=repeat, rule_version=report['provenance']['rule_version'])
                    pp = destination / name / 'repeats' / str(repeat) / (image_id + '.json')
                    write_json(pp, prediction)
                    if repeat == 0:
                        write_json(destination / name / 'predictions' / (image_id + '.json'), prediction)
                    record.update(prediction_file=str(pp.relative_to(destination)), prediction_sha256=sha256(pp))
                    report['records'].append(record)
                    report['worker_events'] = getattr(detector, 'events', [])
                    report['detector_load_seconds'] = detector.load_seconds
                    write_json(report_path, report)
        report['status'] = 'completed_with_failures' if any(r['status'] != 'ok' for r in report['records']) else 'completed'
        report['phase'] = 'finished'
        report['detector_load_seconds'] = detector.load_seconds
        report['worker_events'] = getattr(detector, 'events', [])
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status='interrupted' if isinstance(exc, KeyboardInterrupt) else 'failed',
                      fatal_error={'type': type(exc).__name__, 'message': str(exc)})
        write_json(report_path, report)
        raise
    finally:
        if detector is not None and hasattr(detector, 'close'):
            detector.close()
    write_json(report_path, report)
    return report
