"""Context, date and name boundaries from the 039–041 trials."""

import re
import unicodedata
from .proposals import norm, band, alias

PUBLIC = {"生产日期", "发布日期", "published", "制造日期"}
PRIVATE = {"出生日期", "生日", "dob", "就诊日期", "乘车日期", "dateofbirth"}
DATE = re.compile(r"(?:\d{4}[-./年]\d{1,2}[-./月]\d{1,2}日?|\d{1,2}/\d{1,2}/\d{4})")
NAME = re.compile(r"^(姓名|name)\s*[:：]\s*(.+)$", re.I)


def date_context(row, rows):
    text = norm(row["text"])
    for label in PUBLIC | PRIVATE:
        if text.startswith(label) and DATE.fullmatch(text[len(label) :].lstrip(":")):
            return label
    if not DATE.fullmatch(text):
        return None
    left = [other for other in rows if band(other["bbox"], row["bbox"])]
    if left:
        return norm(max(left, key=lambda other: other["bbox"][2])["text"])
    return None


def localized(row, page):
    x, y, r, b = row["bbox"]
    text = row["text"]
    label = NAME.match(text)
    if label:
        widths = [2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text]
        x += int((r - x) * sum(widths[: label.start(2)]) / sum(widths))
    pad = max(2, round((b - y) * 0.15))
    size = page["display"]["image"]
    return [
        max(0, x - pad),
        max(0, y - pad),
        min(size["width"], r + pad),
        min(size["height"], b + pad),
    ]


def above(row, rows):
    x, y, r, b = row["bbox"]
    h = b - y
    labels = []
    for other in rows:
        left, top, right, bottom = other["bbox"]
        if 0 <= y - bottom <= h and abs(left - x) <= h / 2:
            labels.append(norm(other["text"]))
    return labels[0] if len(labels) == 1 else None


def guarded(page, picks, hits, extra):
    rows = page["regions"]
    by_id = {d["id"]: d for d in picks}
    boxes = {d["id"]: d["bbox"] for d in picks}
    for row in rows:
        key = row["id"]
        label = date_context(row, rows)
        if DATE.fullmatch(norm(row["text"])):
            upper = above(row, rows)
            if upper in PRIVATE or not label:
                label = upper
        if key not in boxes:
            if label in PRIVATE:
                boxes[key] = localized(row, page)
            continue
        kind = by_id[key]["detectionType"]
        if label in PUBLIC and kind == "疑似日期":
            del boxes[key]
        if kind == "姓名" and NAME.match(row["text"]):
            # Preserve original outer margins. Only trim the explicit label side.
            x, y, r, b = boxes[key]
            start = localized(row, page)[0]
            boxes[key] = [max(x, start - round((b - y) * 0.12)), y, r, b]
    result = list(boxes.values())
    for source, kind, box in extra:
        if (
            source == "grid"
            and kind == "unknown"
            and any(
                norm(row["text"]) in {"座位序号", "产品序列号"}
                and band(row["bbox"], box)
                for row in rows
            )
        ):
            continue
        result.append(box)
    # A contained rectangle adds no pixels to the union.
    unique = []
    for x, y, r, b in sorted(
        result, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]), reverse=True
    ):
        if not any(l <= x and t <= y and u >= r and v >= b for l, t, u, v in unique):
            unique.append([x, y, r, b])
    return unique


PRODUCT = {"产品序列号", "生产批号", "产品批号", "商品序列号"}
ACCOUNT = {
    "银行账号",
    "银行卡号",
    "账号",
    "收款账号",
    "卡号",
    "账户",
    "身份证号",
    "学号",
    "工号",
}


def neighbors(row, rows):
    x, y, r, b = row["bbox"]
    h = b - y
    left, upper = [], []
    for other in rows:
        l, t, u, v = other["bbox"]
        label = norm(other["text"])
        if band(other["bbox"], row["bbox"]):
            left.append((u, label, abs(t + v - y - b)))
        # OCR padding can make adjacent lines overlap. Only use this tolerance
        # to retain sensitive candidates, never to suppress a digit string.
        if (
            -0.25 * h <= y - v <= 1.5 * h
            and min(r, u) - max(x, l) >= min(r - x, u - l) * 0.5
        ):
            upper.append(label)
    return sorted(left, reverse=True), upper


def clear_product(row, rows):
    if not re.fullmatch(r"[0-9]{8,19}", norm(row["text"])):
        return False
    left, upper = neighbors(row, rows)
    if not left or left[0][1] not in PRODUCT:
        return False
    x, y, _, b = row["bbox"]
    end, _, offset = left[0]
    if x - end > 4 * (b - y) or offset > 0.6 * (b - y):
        return False
    labels = upper + [label for _, label, _ in left]
    return not any(label in alias or label in ACCOUNT for label in labels)


def revise(page, boxes, picks, extra):
    rows = page["regions"]
    by_id = {row["id"]: row for row in rows}
    removable, protected = set(), {tuple(box) for _, _, box in extra}
    for pick in picks:
        row = by_id.get(pick["id"])
        bounds = tuple(pick["bbox"])
        if row and pick["detectionType"] == "疑似敏感编号" and clear_product(row, rows):
            removable.add(bounds)
        else:
            protected.add(bounds)
    result = [box for box in boxes if tuple(box) not in removable - protected]
    for row in rows:
        if not DATE.fullmatch(norm(row["text"])):
            continue
        _, upper = neighbors(row, rows)
        if not PRIVATE.intersection(upper):
            continue
        x, y, r, b = row["bbox"]
        if not any(l <= x and t <= y and u >= r and v >= b for l, t, u, v in result):
            result.append(localized(row, page))
    return result
