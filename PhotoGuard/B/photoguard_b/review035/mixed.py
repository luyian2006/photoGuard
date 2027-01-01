"""Mixed identifiers. Keep all existing proposals, add whole OCR rows for review."""

import re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
from . import fields027 as old

LABEL = re.compile(
    r"学籍号|学号|学生号|考生号|考号|准考证|报名号|工号|员工号|员工编号|职工号|证件号|护照号|档案号|编号|(?:student|candidate|staff|employee|exam|passport)\s*(?:id|no\.?|number|code)\b",
    re.I,
)
TOKEN = re.compile(
    r"(?<![A-Za-z0-9])[A-Za-z0-9]+(?:[ _./-]+[A-Za-z0-9]+)*(?![A-Za-z0-9])"
)


def norm(s):
    return (
        unicodedata.normalize("NFKC", s)
        .translate(str.maketrans("‐‑–—−", "-----"))
        .strip()
    )


def fits(s, context=False):
    cleaned = re.sub("[ _./-]+", "", s)
    digits = sum(c.isdigit() for c in cleaned)
    if context:
        return 3 <= len(cleaned) <= 32 and digits >= 2
    return 5 <= len(cleaned) <= 24 and digits >= 3 and digits < len(cleaned)


def plausible(s, context=False):
    return any(fits(m[0], context) for m in TOKEN.finditer(s))


def matches(rows, context=True):
    hits = {}
    for row in rows:
        s = norm(row["text"])
        if plausible(s):
            hits[row["id"]] = "字母和数字混合编号"
        label = LABEL.search(s)
        if not context or not label:
            continue
        if plausible(s[label.end() :], True):
            hits[row["id"]] = "编号标签后有疑似编号"
        else:
            for other in rows:
                if row is other:
                    continue
                v = norm(other["text"]).strip(": #")
                if not TOKEN.fullmatch(v) or not fits(v, True):
                    continue
                if old.neighbor(row, other, True) or old.neighbor(row, other):
                    hits[other["id"]] = "学号、工号等标签的邻近编号"
    return hits


def propose(page, mode="029"):
    if mode not in ("027", "pattern", "029"):
        raise ValueError(mode)
    base = old.propose(page)
    if mode == "027":
        return base
    picked = {r["id"]: r for r in base["detections"]}
    hits = matches(page["regions"], mode == "029")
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
