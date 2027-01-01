"""D044 display candidates for the local PhotoGuard workbench."""

import cv2

from ..review035 import columns, ner, variant
from . import context, filters, geometry
from .proposals import additions


TYPES = {
    "otp": "验证码",
    "grid": "分格号码",
    "bank": "金融账号",
    "id": "身份证号",
    "secret": "认证信息",
    "campus": "学号／工号",
    "qq": "QQ 账号",
    "wechat": "微信账号",
    "social": "社交账号",
    "document": "证件号",
    "phone": "电话号码",
    "mail": "邮箱",
    "address": "地址",
    "person": "姓名",
    "unknown": "分格号码",
}


def display(page, boxes, picks, extra, otp_boxes):
    """Keep the OCR identity of existing picks and give merged fields their own IDs."""
    original = {tuple(d["bbox"]): d for d in picks}
    sources = {tuple(box): (source, kind) for source, kind, box in extra}
    detections = []
    rows = page["regions"]
    used = {row["id"] for row in rows}
    next_id = len(rows) + 1
    for box in boxes:
        key = tuple(box)
        if key in original:
            detections.append(original[key])
            continue
        if key in otp_boxes:
            kind, reason = "验证码", "验证码标签与相邻数字"
        elif key in sources:
            source, code = sources[key]
            kind = TYPES[code]
            reason = "连续分格号码" if source == "grid" else "标签与相邻字段匹配"
        else:
            kind, reason = "个人关联日期", "日期与个人信息标签相邻"
        x, y, r, b = box
        values = []
        for row in rows:
            l, t, u, v = row["bbox"]
            if x <= (l + u) / 2 < r and y <= (t + v) / 2 < b:
                values.append(row["text"])
        while f"T{next_id:04d}" in used:
            next_id += 1
        field = dict(
            id=f"T{next_id:04d}",
            bbox=box,
            category="text",
            text=" ".join(values),
            detectionType=kind,
            matchReason=reason + "，请复核",
        )
        next_id += 1
        detections.append(field)
    return dict(page["display"], detections=detections)


def enhance(page, image, *, ranked=True, scoped=False, bounded=False):
    reviewed, _ = review_with_picks(page, image, ranked=ranked, scoped=scoped, bounded=bounded)
    return reviewed


def review_with_picks(page, image, *, ranked=True, scoped=False, bounded=False, evidence=None):
    """Expose the same proposal pass to the optional strength adapter."""
    rows = page["regions"]
    people = {
        row["id"]
        for row, hit in zip(rows, ner.infer([row["text"] for row in rows]))
        if hit
    }
    structured = columns.propose(page)
    if evidence is not None:
        evidence.update(people=people, structured=structured["detections"])
    picks = variant(page, structured, people, "D")["detections"]
    if bounded:
        picks = geometry.before_dedup(page, picks)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    extra = list(additions(gray, rows))
    boxes = context.guarded(page, picks, people, extra)
    boxes = context.revise(page, boxes, picks, extra)
    boxes = filters.filter_labels(rows, picks, boxes, extra)
    boxes = filters.reduce_short(rows, picks, boxes, extra, people)
    if ranked:
        boxes = filters.reduce_ranked(rows, picks, boxes, extra, people)
    boxes = filters.restore_name_bounds(rows, picks, boxes)
    boxes = filters.trim_places(page, boxes, picks, extra, people)
    final = filters.supplement(boxes, filters.otp_values(rows), image.shape)
    otp_boxes = {tuple(box) for box in final[len(boxes) :]}
    reviewed = display(page, final, picks, extra, otp_boxes)
    if scoped:
        from .scoped import filter_display
        scoped_review = filter_display(page, reviewed, people)
        if bounded:
            scoped_review = geometry.after_review(page, scoped_review)
        return scoped_review, reviewed["detections"]
    return reviewed, picks
