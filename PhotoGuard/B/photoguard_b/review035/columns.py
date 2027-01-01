"""Add optional short-code and vertical ID column proposals over frozen 029."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
from . import mixed

norm = mixed.norm


def code(row):
    v = norm(row["text"]).strip(": #")
    if mixed.TOKEN.fullmatch(v):
        return re.sub("[ _./-]+", "", v)
    return ""


def short(v):
    digits = sum(c.isdigit() for c in v)
    return (len(v) == 5 and digits == 5) or (3 <= len(v) <= 5 and 2 <= digits < len(v))


def aligned(a, b):
    x, y, r, t = a["bbox"]
    l, z, u, v = b["bbox"]
    h = max(t - y, v - z, 1)
    return min(abs(x - l), abs(x + r - l - u) / 2) <= 1.1 * h and abs(y + t - z - v) > h


def columns(rows):
    # Follow vertically contiguous cells. A non-code row breaks the chain.
    result = set()
    for anchor in rows:
        label = mixed.LABEL.fullmatch(norm(anchor["text"]).strip(": #"))
        if not label and not mixed.plausible(code(anchor)):
            continue
        for direction in [1] if label else [1, -1]:
            top = anchor["bbox"][1]
            chain = []
            prev = anchor
            for row in sorted(
                (
                    r
                    for r in rows
                    if direction * (r["bbox"][1] - top) > 0 and aligned(anchor, r)
                ),
                key=lambda r: abs(r["bbox"][1] - top),
            ):
                _, y, _, b = prev["bbox"]
                _, z, _, t = row["bbox"]
                if abs(z - y) > 6 * max(b - y, t - z):
                    break
                v = code(row)
                if not (2 <= len(v) <= 24 and any(c.isdigit() for c in v)):
                    break
                chain.append(row)
                prev = row
            if label or any(mixed.plausible(code(r)) for r in chain):
                result.update(r["id"] for r in chain)
    return result


def propose(page, mode="030"):
    if mode not in ("029", "short", "column", "030"):
        raise ValueError(mode)
    base = mixed.propose(page)
    if mode == "029":
        return base
    rows = page["regions"]
    hits = {}
    if mode in ("short", "030"):
        hits.update({r["id"]: "短编号" for r in rows if short(code(r))})
    if mode in ("column", "030"):
        for key in columns(rows):
            hits[key] = "同列编号"
    picked = {r["id"]: r for r in base["detections"]}
    hits = {k: v for k, v in hits.items() if k not in picked}
    w, h = (base["image"][k] for k in ("width", "height"))
    for row in page["regions"]:
        key = row["id"]
        if key not in hits:
            continue
        x, y, r, b = row["bbox"]
        pad = max(2, round(0.35 * (b - y)))
        prev = picked.get(key)
        l, t, u, v = prev["bbox"] if prev else row["bbox"]
        box = [
            max(0, min(l, x - pad)),
            max(0, min(t, y - pad)),
            min(w, max(u, r + pad)),
            min(h, max(v, b + pad)),
        ]
        picked[key] = dict(
            id=key,
            category="text",
            text=row["text"],
            bbox=box,
            detectionType=(prev["detectionType"] if prev else "疑似编号"),
            matchReason=(prev["matchReason"] + "；" if prev else "")
            + hits[key]
            + "，请复核",
        )
    return dict(base, detections=list(picked.values()))
