"""035-D: preserve 030 and supplement names using offline multilingual NER."""

import json, re, functools, gzip, hashlib
from pathlib import Path
from . import names, columns, rank032 as rank, ner


@functools.lru_cache(None)
def model():
    with gzip.open(Path(__file__).with_name("hard_model.json.gz"), "rt", encoding="utf8") as stream:
        return json.load(stream)


def positive(text):
    bias, weights = model()
    return bias + sum(weights.get(hashlib.sha256(k.encode()).hexdigest(), 0)
                      for k in rank.vector(text)) >= 0


def limited(text):
    s = rank.clean(text)
    # Require two to four title-case or upper-case words and positive classifier margin.
    if not re.fullmatch(r"[A-Z][A-Za-z’'-]+(?: +[A-Z][A-Za-z’'-]+){1,3}", s):
        return False
    return positive(s)


def variant(page, base, ner, mode):
    if mode == "A":
        return base
    if mode not in ("B", "C", "D"):
        raise ValueError(mode)
    w, h = (base["image"][k] for k in ("width", "height"))
    ds = {d["id"]: d for d in base["detections"]}
    for row in page["regions"]:
        key, text = row["id"], row["text"]
        x, y, r, b = row["bbox"]
        pads = []
        if key in ner:
            pads.append(max(3, round(0.35 * (b - y))))
        if mode in ("C", "D") and rank.context(text):
            pads.append(max(2, round(0.3 * (b - y))))
        if mode == "D" and names.plausible(text) and limited(text):
            pads.append(max(3, round(0.4 * min(r - x, b - y))))
        if not pads:
            continue
        pad = max(pads)
        prev = ds.get(
            key,
            dict(
                id=key,
                text=text,
                category="text",
                bbox=row["bbox"],
                detectionType="疑似姓名",
                matchReason="姓名补选，请复核",
            ),
        )
        l, t, u, v = prev["bbox"]
        ds[key] = dict(
            prev,
            bbox=[
                max(0, min(l, x - pad)),
                max(0, min(t, y - pad)),
                min(w, max(u, r + pad)),
                min(h, max(v, b + pad)),
            ],
        )
    return dict(base, detections=list(ds.values()))


def enhance(page):
    rows = page["regions"]
    hits = {
        r["id"] for r, hit in zip(rows, ner.infer([r["text"] for r in rows])) if hit
    }
    return variant(page, columns.propose(page), hits, "D")
