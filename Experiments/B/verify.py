"""Offline verification of experiment 056. Python 3.10+, no external dependencies."""
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEVELS = ('explicit', 'field', 'ner', 'recall')


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def development(totals):
    folder = ROOT / 'dev28'
    pages = read(folder / 'labels.json')
    check(len(pages) == 28, 'page count')
    for page in pages:
        image = folder / page['file']
        check(hashlib.sha256(image.read_bytes()).hexdigest() == page['sha256'], image)
        predictions = read(folder / 'predictions' / (image.stem + '.json'))
        for level, total in enumerate(totals, 1):
            total.update(pages=1, candidates=sum(p['level'] <= level for p in predictions))
        for m in page['marks']:
            left, top, right, bottom = m['bbox']
            width = right - left
            packed = bytes.fromhex(m['ink'])
            # Earliest selected rectangle at each labelled ink pixel.
            counts = Counter()
            nearby = [p for p in predictions if p['bbox'][0] < right and p['bbox'][2] > left
                      and p['bbox'][1] < bottom and p['bbox'][3] > top]
            for i in range(width * (bottom - top)):
                if not packed[i // 8] & (128 >> (i % 8)):
                    continue
                x, y = left + i % width, top + i // width
                first = 5
                for p in nearby:
                    a, b, c, d = p['bbox']
                    if a <= x < c and b <= y < d:
                        first = min(first, p['level'])
                counts[first] += 1
            yield m['role'], m['category'], sum(counts.values()), [
                sum(counts[j] for j in range(1, k + 1)) for k in range(1, 5)]


def history(name):
    with (ROOT / '056' / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            yield row['role'], row['category'], int(row['area']), [int(row[k]) for k in LEVELS]


def verify(name):
    ref = read(ROOT / '056' / (name + '_summary.json'))
    totals = [Counter() for _ in LEVELS]
    cats = [defaultdict(Counter) for _ in LEVELS]
    rows = development(totals) if name == 'dev28' else history(name)
    for role, category, area, values in rows:
        check(role in ('keep', 'hide') and area > 0 and 0 <= min(values)
              and max(values) <= area and values == sorted(values), (role, area, values))
        for t, c, n in zip(totals, cats, values):
            if role == 'keep':
                t.update(ordinary=1, touched=int(n > 0), ordinary_pixels=area, masked_pixels=n)
            else:
                field = 'full' if n == area else 'partial' if n else 'zero'
                t['sensitive'] += 1
                t[field] += 1
                c[category]['n'] += 1
                c[category][field] += 1
    for k, t, c in zip(LEVELS, totals, cats):
        expected = Counter(ref['totals'][k])
        if name != 'dev28':
            for key in ('pages', 'candidates'):
                del expected[key]
        check(t == expected, (name, k, t, expected))
        check(dict(c) == ref['categories'][k], (name, k, c))
        print(name, k, 'full', t['full'], '/', t['sensitive'], 'zero', t['zero'],
              'touched', t['touched'], '/', t['ordinary'])


if __name__ == '__main__':
    for batch in ('dev28', 'history63', 'history038'):
        verify(batch)
    print('PASS')
