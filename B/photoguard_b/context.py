"""Optional v1 page context refinement. All selections use original OCR boxes."""
from collections import defaultdict
import re
import unicodedata

from . import rules
from .enhanced import (
    EnhancedClassifier, HEADERS, NAME_HEADERS, aligned_boxes, is_name_value, normalize,
)

VERSION = "candidate-context-010b"
TITLES = HEADERS | {"工位", "编号", "职位", "收件人", "收货人", "电子邮箱", "邮箱",
                    "收件地址", "收货地址", "身份证号", "证件号", "手机", "联系电话"}
FORMATS = {
    "phone": {"电话", "手机", "手机号", "手机号码", "联系电话", "联系电话号码", "联系方式"},
    "email": {"电子邮箱", "电子邮件", "邮件地址", "邮箱", "email", "e-mail"},
    "id_number": {"身份证号", "身份证号码", "证件号", "证件号码", "公民身份号码"},
}


def _matches(category, value):
    if category == "email":
        return bool(rules.EMAIL.fullmatch(value))
    value = value.replace("-", "")
    if category == "phone":
        return bool(rules.PHONE.fullmatch(value))
    return rules.valid_identity(value.upper())


def _right_neighbors(i, boxes):
    """Only consider the next values on this baseline, never skip an intervening label."""
    _, y, edge, bottom = boxes[i]
    height = max(1, bottom - y)
    candidates = []
    for j, (x, top, right, end) in enumerate(boxes):
        if j == i or x < edge - .2 * height:
            continue
        overlap = min(end, bottom) - max(top, y)
        if overlap >= .55 * min(height, end - top):
            candidates.append((x, j))
    for x, j in sorted(candidates):
        yield x - edge, j
        edge = boxes[j][2]


def _fragments(texts, boxes):
    for i, label in enumerate(texts):
        category = next((key for key, labels in FORMATS.items() if label in labels), None)
        if category is None:
            continue
        h = max(1, boxes[i][3] - boxes[i][1])
        parts = []
        skipped = False
        for gap, j in _right_neighbors(i, boxes):
            if gap > (3 if parts else 8) * h or gap < -.55 * h or len(parts) == 3:
                break
            value = texts[j]
            # A short empty detection can interrupt a valid split ID. Accept
            # only if the reconstructed date and checksum pass below.
            if (category == "id_number" and parts and not skipped and not value
                    and boxes[j][2] - boxes[j][0] <= h):
                skipped = True
                continue
            if category == "email" and not parts and _matches(category, value):
                yield j, category
                break
            pattern = r"[a-z0-9_.+@%-]+" if category == "email" else r"[0-9x-]+"
            if not re.fullmatch(pattern, value) or _matches(category, value):
                break
            parts.append(j)
            if len(parts) >= 2 and _matches(category, "".join(texts[k] for k in parts)):
                for k in parts:
                    yield k, category
                break


def _table_context(texts, boxes, original_names):
    headers, inferred = set(), set()
    for i, s in enumerate(texts):
        if s not in NAME_HEADERS:
            continue
        x, y, _, b = boxes[i]
        h = max(1, b-y)
        line = [j for j, box in enumerate(boxes) if abs(box[1]-y) < .55*h]
        if len(line) < 2 or not all(texts[j] in TITLES for j in line):
            continue
        # Confirm at least two data rows before suppressing a label-derived hit.
        rows = []
        for j in sorted(range(len(boxes)), key=lambda n: boxes[n][1]):
            l, top, _, _ = boxes[j]
            if not b-.2*h <= top <= b+20*h or abs(l-x) > h:
                continue
            if texts[j] in TITLES | {"备注", "合计", "小计", "总计", "签字", "说明"}:
                break
            if is_name_value(texts[j]) and any(
                abs(left-x) > h and abs(t-top) < .55*h
                and any(abs(left-boxes[k][0]) < h for k in line if k != i)
                for left, t, _, _ in boxes
            ):
                rows.append(j)
        if len(rows) >= 2:
            headers.update(line)
            inferred.update(rows)

    # Use only the original votes. New guesses must not reinforce one another.
    if len(original_names) >= 4:
        for i, s in enumerate(texts):
            if i in original_names or not is_name_value(s) or s in TITLES:
                continue
            x, y, _, b = boxes[i]
            h = max(1, b-y)
            col = [j for j, (l, t, _, _) in enumerate(boxes)
                   if abs(l-x) < .6*h and abs(t-y) < 12*h]
            if len(col) < 5 or len(original_names.intersection(col)) < .8 * len(col):
                continue
            if all(is_name_value(texts[j]) and texts[j] not in TITLES
                   and any(abs(l-x) > h and abs(t-boxes[j][1]) < .55*h
                           for l, t, _, _ in boxes) for j in col):
                inferred.add(i)
    return headers, inferred - headers


def refine(rows):
    """Refine the detached output from EnhancedClassifier in place."""
    boxes = aligned_boxes(rows)
    texts = [normalize(row["text"]).strip(":") for row in rows]
    names = {i for i, row in enumerate(rows)
             if any(h["category"] == "person_name" for h in row["hits"])}
    headers, inferred = _table_context(texts, boxes, names)
    additions = defaultdict(dict)
    for i in inferred:
        additions[i]["person_name"] = "多行同列姓名候选"
    for i, category in _fragments(texts, boxes):
        additions[i][category] = "同一行字段标签及分段格式匹配"
    for i, row in enumerate(rows):
        hits = row["hits"]
        if i in headers:
            hits[:] = [h for h in hits if not (
                h["category"] == "person_name" and h.get("context_region_id") is not None)]
        for category, reason in additions[i].items():
            if not any(h["category"] == category for h in hits):
                hits.append(dict(category=category, reason=reason,
                                 span=[0, len(unicodedata.normalize("NFKC", row["text"]))]))
        row.update(rule_version=VERSION, sensitive_type=hits[0]["category"] if hits else None)
    return rows


class ContextClassifier(EnhancedClassifier):
    def __call__(self, regions):
        return refine(super().__call__(regions))
