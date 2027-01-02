"""Read-only audit recount. Run from any directory; no images or training required."""
from pathlib import Path
from collections import Counter
import json
import zipfile

ROOT = Path(__file__).resolve().parent


def count(text, wider):
    lines = text.splitlines()
    names, rows = [], []
    i = zero = placeholders = 0
    while i < len(lines):
        name, n = lines[i], int(lines[i + 1])
        assert name.endswith('.jpg')
        names.append(name)
        i += 2
        zero += n == 0
        for line in lines[i:i + n]:
            row = list(map(float, line.split()))
            assert len(row) == (10 if wider else 9)
            rows.append(row)
        i += n
        if n == 0 and i < len(lines) and not lines[i].endswith('.jpg'):
            assert all(float(v) == 0 for v in lines[i].split())
            placeholders += 1
            i += 1
    valid = [r for r in rows if r[2] > 0 and r[3] > 0
             and (not wider or r[7] == 0)]
    result = dict(images=len(names), unique_names=len(set(names)), boxes=len(rows),
                  zero_images=zero, placeholder_rows=placeholders,
                  eligible_boxes=len(valid),
                  nonpositive_wh=sum(r[2] <= 0 or r[3] <= 0 for r in rows),
                  small_area_lt1024=sum(r[2] * r[3] < 1024 for r in valid),
                  short_side_lt16=sum(min(r[2:4]) < 16 for r in valid))
    if wider:
        result['invalid'] = sum(r[7] != 0 for r in rows)
        for key, col in [('blur', 4), ('expression', 5), ('illumination', 6),
                         ('occlusion', 8), ('pose', 9)]:
            result[key] = dict(Counter(int(r[col]) for r in valid))
    else:
        result['conditions'] = dict(Counter(n.split('/')[0] for n in names))
        result['tail_values'] = sorted(set(tuple(r[4:]) for r in rows))
    return result


if __name__ == '__main__':
    out = {}
    for archive, wider in [('wider_annotations.zip', True), ('ufdd_annotations.zip', False)]:
        with zipfile.ZipFile(ROOT / archive) as z:
            for name in z.namelist():
                if name.endswith('.txt') and 'bbx_gt' in name:
                    out[name] = count(z.read(name).decode(), wider)
    print(json.dumps(out, indent=2))
