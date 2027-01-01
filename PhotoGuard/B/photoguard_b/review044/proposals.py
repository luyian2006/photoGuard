"""Local supplemental review boxes, no OCR text written to output."""

from pathlib import Path
import re, json, unicodedata
import cv2, numpy as np


def norm(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s).casefold()).strip(":#：")


rules = json.loads(Path(__file__).with_name("labels.json").read_bytes())
alias = {norm(t): r["kind"] for r in rules for t in r["aliases"]}
patterns = {r["kind"]: re.compile(r["pattern"]) for r in rules}
lengths = {
    "id": {15, 18},
    "bank": set(range(12, 22)),
    "otp": set(range(4, 9)),
    "phone": {10, 11},
    "qq": set(range(5, 13)),
    "campus": set(range(4, 21)),
}


def valid(k, text):
    s = norm(text)
    if k in lengths:
        s = s.replace("-", "").replace("×", "x")
    return bool(
        s not in alias
        and patterns[k].fullmatch(s)
        and (k not in ("campus", "document") or re.search("[0-9]", s))
    )


def band(a, b):
    x, y, r, t = a
    l, z, u, v = b
    h = max(1, t - y)
    return 0 <= l - r <= 7 * h and abs(z + v - y - t) <= 0.82 * max(h, v - z)


def groups(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    bw = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)[1]
    cs, tree = cv2.findContours(bw, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if tree is None:
        return
    cells = []
    for i, c in enumerate(cs):
        if tree[0, i, 3] < 0:
            continue
        x, y, w, h = cv2.boundingRect(c)
        if (
            min(w, h) < 14
            or not 0.45 <= w / h <= 1.7
            or cv2.contourArea(c) < 0.83 * w * h
        ):
            continue
        cut = bw[y + 3 : y + h - 3, x + 3 : x + w - 3]
        cells.append((x, y, w, h, np.mean(cut > 0) > 0.018))
    current = None
    for a in sorted(cells, key=lambda z: z[1]):
        if current is not None and abs(a[1] - current[0][1]) < 0.24 * current[0][3]:
            current.append(a)
        else:
            if current:
                yield from chain(current)
            current = [a]
    if current:
        yield from chain(current)


def chain(row):
    seq = []
    for c in sorted(row):
        if seq:
            x, y, w, h, _ = seq[-1]
            if not (
                0.7 * w < c[2] < 1.35 * w
                and 0.75 * h < c[3] < 1.3 * h
                and -0.1 * w <= c[0] - x - w < 0.65 * w
            ):
                if len(seq) >= 4:
                    yield seq
                seq = []
        seq.append(c)
    if len(seq) >= 4:
        yield seq


def additions(img, rows):
    height, width = img.shape[:2]
    labels = [
        (alias[norm(d["text"])], d["bbox"]) for d in rows if norm(d["text"]) in alias
    ]

    def pad(box, n=3):
        x, y, r, b = box
        return [max(0, x - n), max(0, y - n), min(width, r + n), min(height, b + n)]

    for kind, box in labels:
        opts = sorted(
            [r for r in rows if band(box, r["bbox"])], key=lambda d: d["bbox"][0]
        )
        if not opts:
            continue
        first = opts[0]["bbox"]
        s = ""
        last = first
        best = None
        for d in opts:
            a = d["bbox"]
            if a[0] - last[2] > 1.6 * (box[3] - box[1]):
                break
            if norm(d["text"]) in alias:
                break
            s += d["text"]
            last = [first[0], min(last[1], a[1]), a[2], max(last[3], a[3])]
            if valid(kind, s):
                best = last
            if kind not in lengths:
                break
        if best:
            yield ("label", kind, pad(best))
    for seq in groups(img):
        if sum(c[4] for c in seq) < 0.5 * len(seq):
            continue
        x, y, w, h, _ = seq[0]
        box = [x, y, seq[-1][0] + seq[-1][2], max(c[1] + c[3] for c in seq)]
        anchors = [
            (a[2], k)
            for k, a in labels
            if band(a, box) or (0 <= y - a[3] < 2 * h and abs(a[0] - x) < 2 * w)
        ]
        if anchors:
            k = max(anchors)[1]
            if len(seq) in lengths.get(k, ()):
                yield ("grid", k, pad(box, 1))
        elif len(seq) in (15, 16, 18, 19):
            digits = sum(
                len(re.findall("[0-9]", norm(r["text"])))
                for r in rows
                if x < sum(r["bbox"][::2]) / 2 < box[2]
                and y < sum(r["bbox"][1::2]) / 2 < box[3]
            )
            if digits >= len(seq) * 0.5:
                yield ("grid", "unknown", pad(box, 1))
