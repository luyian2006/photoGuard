"""Bounds for OCR-backed candidates on the local enhanced profile."""
import re
import unicodedata


EMAIL_PREFIX = re.compile(r"\s*(?:电子邮箱|邮箱地址|邮箱|电子邮件|e-?mail)\s*[:：]\s*", re.I)
TIGHT_TYPES = {"姓名", "疑似姓名", "地址", "疑似地址", "电子邮箱", "邮箱"}


def contains(outer, inner):
    x, y, r, b = outer
    l, t, u, v = inner
    return x <= l < u <= r and y <= t < v <= b


def limit_padding(box, core, padding):
    x, y, r, b = box
    l, t, u, v = core
    return [max(x, l-padding), max(y, t-padding), min(r, u+padding), min(b, v+padding)]


def before_dedup(page, picks):
    rows = {row["id"]: row for row in page["regions"]}
    direct = {d["id"] for d in page["display"]["detections"]}
    size = page["display"]["image"]
    bounds = [0, 0, size["width"], size["height"]]
    output = []
    for pick in picks:
        row = rows.get(pick["id"])
        if not row or not contains(pick["bbox"], row["bbox"]):
            output.append(pick)
            continue
        core = row["bbox"]
        x, y, r, b = core
        box = pick["bbox"]
        if b-y >= 2*(r-x):
            box = limit_padding(box, core, round(.6*(r-x)))
        if (box == bounds and core != bounds and pick["id"] not in direct
                and not row.get("hits") and pick["matchReason"] == "姓名补选，请复核"):
            box = core
        output.append(dict(pick, bbox=box) if box != pick["bbox"] else pick)
    return output


def after_review(page, reviewed, *, margin=True, email=True):
    rows = {row["id"]: row for row in page["regions"]}
    direct = {d["id"]: d for d in page["display"]["detections"]}
    output = []
    for pick in reviewed["detections"]:
        row = rows.get(pick["id"])
        if not row or pick["detectionType"] not in TIGHT_TYPES or not contains(pick["bbox"], row["bbox"]):
            output.append(pick)
            continue
        core = row["bbox"]
        l, t, r, b = core
        box = pick["bbox"]
        if r-l >= 2*(b-t):
            original = direct.get(pick["id"])
            hits = row.get("hits", [])
            text = unicodedata.normalize("NFKC", row["text"])
            if (email and original and "局部复识通过" in original["matchReason"]
                    and len(hits) == 1 and hits[0]["category"] == "email"
                    and original["bbox"] != core and contains(core, original["bbox"])):
                start, end = hits[0]["span"]
                if end == len(text) and EMAIL_PREFIX.fullmatch(text[:start]):
                    # Retain the vertical and right-side coverage of the reviewed box.
                    box = [original["bbox"][0], box[1], box[2], box[3]]
            elif margin:
                box = limit_padding(box, core, round(.25*(b-t)))
        output.append(dict(pick, bbox=box) if box != pick["bbox"] else pick)
    return dict(reviewed, detections=output)
