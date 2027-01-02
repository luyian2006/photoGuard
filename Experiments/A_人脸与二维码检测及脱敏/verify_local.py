"""Verify published evidence with the standard library; never load a model."""
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean, median

ROOT = Path(__file__).resolve().parent
EXTERNAL = ROOT / 'local/experiments/final_independent_test_400/runs/final'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def rows(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def close(actual, expected, label):
    require(math.isclose(float(actual), float(expected), rel_tol=1e-8, abs_tol=1e-9),
            f'{label}: {actual} != {expected}')


def aggregate(row, label):
    gt = int(row.get('targets', row.get('gt', 0)))
    tp, fp, fn = (int(row[k]) for k in ('tp', 'fp', 'fn'))
    require(min(gt, tp, fp, fn) >= 0 and tp + fn == gt, f'{label}: counts')
    for key, numerator, denominator in [('precision', tp, tp + fp), ('recall', tp, gt),
                                        ('f1', 2 * tp, 2 * tp + fp + fn)]:
        if row.get(key) not in (None, ''):
            close(row[key], numerator / denominator if denominator else 0, label + '/' + key)
    if row.get('images'):
        close(row['fp_per_image'], fp / int(row['images']), label + '/FP per image')
    for key, numerator, denominator in [
        ('small_recall', 'small_tp', 'small_targets'),
        ('negative_false_alarm_rate', 'negative_images_with_fp', 'negative_images'),
        ('coverage_ge95_ratio', 'coverage_ge95_targets', 'targets'),
        ('all_targets_detected_positive_ratio', 'all_targets_detected_positive_images', 'positive_images')
    ]:
        if row.get(key) not in (None, ''):
            close(row[key], int(row[numerator]) / int(row[denominator]), label + '/' + key)


def per_image(summary, data, label):
    require(len(data) == int(summary['images']), label + ': image count')
    require(len({r['id'] for r in data}) == len(data), label + ': duplicate IDs')
    for record in data:
        gt, tp, fp, fn, predictions = (int(record[k]) for k in ('gt', 'tp', 'fp', 'fn', 'predictions'))
        require(min(gt, tp, fp, fn, predictions) >= 0 and gt == tp + fn and predictions == tp + fp,
                label + ': invalid per-image counts')
        require(record['all_targets_detected'].lower() == str(fn == 0).lower(),
                label + ': all-target flag')
    for destination, source in [('targets', 'gt'), ('tp', 'tp'), ('fp', 'fp'), ('fn', 'fn')]:
        require(sum(int(r[source]) for r in data) == int(summary[destination]), label + '/' + destination)
    positive = [r for r in data if int(r['gt']) > 0]
    negative = [r for r in data if int(r['gt']) == 0]
    require(len(positive) == int(summary['positive_images']), label + ': positive denominator')
    require(len(negative) == int(summary['negative_images']), label + ': negative denominator')
    require(sum(int(r['fp']) > 0 for r in negative) == int(summary['negative_images_with_fp']),
            label + ': negative false alarms')
    require(sum(int(r['fn']) == 0 for r in positive) == int(summary['all_targets_detected_positive_images']),
            label + ': positive all-target count')
    close(summary['all_targets_detected_all_images_ratio'],
          sum(int(r['fn']) == 0 for r in data) / len(data), label + ': all-image target rate')
    coverage = sum(float(r['mean_gt_coverage']) * int(r['gt']) for r in positive) / int(summary['targets'])
    close(summary['mean_gt_coverage'], coverage, label + ': GT-weighted coverage')
    times = sorted(float(r['inference_seconds']) for r in data)
    require(all(math.isfinite(t) and t >= 0 for t in times), label + ': timing values')
    close(summary['mean_inference_seconds'], fmean(times), label + ': mean latency')
    close(summary['median_inference_seconds'], median(times), label + ': median latency')
    position = (len(times) - 1) * .95
    left = math.floor(position)
    p95 = times[left] + (times[min(left + 1, len(times) - 1)] - times[left]) * (position - left)
    close(summary['p95_inference_seconds'], p95, label + ': p95 latency')
    aggregate(summary, label)


def verify_sources():
    archive = read(ROOT / 'archive_sources.json')
    historical = archive['files']
    for item in historical:
        data = (ROOT / item['path']).read_bytes()
        blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
        require(blob == item['git_blob_sha'], 'historical blob: ' + item['path'])
    local = read(ROOT / 'local_sources.json')['files']
    for item in local:
        data = (ROOT / item['path']).read_bytes()
        require(len(data) == item['bytes'] and hashlib.sha256(data).hexdigest() == item['sha256'],
                'local source: ' + item['path'])
    inventory = read(ROOT / 'submission_files.json')['files']
    actual = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file()}
    require(actual == {x['path'] for x in inventory} | {'submission_files.json'}, 'file inventory mismatch')
    for item in inventory:
        data = (ROOT / item['path']).read_bytes()
        require(len(data) == item['bytes'] and hashlib.sha256(data).hexdigest() == item['sha256'],
                'submission content: ' + item['path'])
    for p in actual:
        path = Path(p)
        require(path.suffix.lower() not in {'.jpg', '.jpeg', '.webp', '.onnx', '.pt', '.pth', '.sqlite',
                                           '.zip', '.npz', '.pyc', '.pdf'}, 'excluded material: ' + p)
        require(not any(part in {'.venv', '__pycache__', 'runtime_cache', 'weights', 'datasets'}
                        for part in path.parts), 'excluded directory: ' + p)
    return len(historical), len(local), len(actual)


def main():
    for summary in read(EXTERNAL / 'summary.json'):
        task = summary['task']
        require(summary['complete'] and not summary['smoke_only'] and summary['images'] == 400,
                task + ': complete external evaluation required')
        require(summary == read(EXTERNAL / task / 'summary.json'), task + ': summary agreement')
        data = rows(EXTERNAL / task / 'results.csv')
        per_image(summary, data, task)
        for name in ('scene_statistics.csv', 'single_multi_statistics.csv'):
            groups = rows(EXTERNAL / task / name)
            for group in groups:
                aggregate(group, task + '/' + name + '/' + group['group'])
            # Single/multiple excludes negative images; scene groups include them.
            for key in ('targets', 'tp', 'fn'):
                require(sum(int(g[key]) for g in groups) == summary[key], task + '/' + name + '/' + key)
            if name == 'scene_statistics.csv':
                for key in ('images', 'fp', 'coverage_ge95_targets'):
                    require(sum(int(g[key]) for g in groups) == summary[key], task + ': scene/' + key)
        sizes = rows(EXTERNAL / task / 'scale_statistics.csv')
        for group in sizes:
            gt, tp, fn = (int(group[k]) for k in ('targets', 'tp', 'fn'))
            require(tp + fn == gt, task + ': size counts')
            if gt:
                close(group['recall'], tp / gt, task + ': size recall')
            else:
                require(group['recall'] == '', task + ': missing size must be N/A')
        for key in ('targets', 'tp', 'fn'):
            require(sum(int(g[key]) for g in sizes) == summary[key], task + ': scale/' + key)
        if task == 'qr':
            parts = read(EXTERNAL / 'qr/partition_summaries.json')
            for part in parts:
                subset = [r for r in data if r['evaluation_partition'] == part['partition']]
                per_image(part, subset, part['partition'])
            for key in ('images', 'targets', 'tp', 'fp', 'fn', 'coverage_ge95_targets'):
                require(sum(p[key] for p in parts) == summary[key], 'QR partition total/' + key)
            limited = read(EXTERNAL / 'qr/limited_holdout_summary.json')
            require(limited == parts[0] and limited['images'] == 2, 'two-file holdout boundary')
    diagnostic = read(ROOT / 'local/experiments/face_reliability_ablation/results/metrics.json')
    for group in diagnostic['full400'] + diagnostic['paired_trace_subset']:
        if group['status'] == 'COMPLETE':
            aggregate(group, 'diagnostic/' + group['scope'] + '/' + group['group'])
        else:
            require(group['status'] == 'UNAVAILABLE_missing_prefilter_cache' and
                    all(group[k] is None for k in ('images', 'targets', 'tp', 'fp', 'fn', 'recall')),
                    'unmeasured ablation must remain unavailable')
    require(diagnostic['trace_images'] == 2 and diagnostic['untraced_images'] == 398,
            'post-test diagnostic sample boundary')
    full = read(ROOT / 'local/experiments/face_detection/outputs/evaluation/full/summary.json')
    summary_rows = rows(ROOT / 'metrics_summary.csv')
    for row in summary_rows:
        require((ROOT / row['source']).is_file(), 'missing metric source: ' + row['source'])
        if row['model'] in full and row['dataset'] == 'WIDER Val':
            record = full[row['model']]
            selected = record['selected']
            for key in ('threshold', 'precision', 'recall', 'f1', 'tp', 'fp', 'fp_per_image', 'small_recall'):
                close(row[key], selected[key], 'WIDER original/' + row['model'] + '/' + key)
            close(row['gt'], record['GT'], 'WIDER denominator')
            close(row['ap50'], record['AP50_floor_0.01'], 'WIDER AP50')
        if row['model'] == 'QR V2 native best':
            training = rows(ROOT / row['source'])
            native = [r for r in training if all(math.isclose(float(r[column]), float(row[key]), abs_tol=1e-9)
                       for column, key in [('metrics/precision(B)', 'precision'), ('metrics/recall(B)', 'recall'),
                                           ('metrics/mAP50(B)', 'ap50'), ('metrics/mAP50-95(B)', 'map50_95')])]
            require(len(native) == 1 and int(native[0]['epoch']) == 4, 'QR native epoch-4 provenance')
    historical, local, total = verify_sources()
    print(f'PASS: 800 per-image records, scene/scale/partition totals, coverage/latency arithmetic, '
          f'two-file holdout and two-image diagnostic boundaries; {historical} historical blobs, '
          f'{local} local sources and {total} submission files verified. No model inference.')


if __name__ == '__main__':
    main()
