"""Restrict weak short-name proposals and suppress standalone form headings."""
import re

from ..review035 import expanded, surname
from .filters import ANCHORS, LABELS, weak, intersects

ROLES = ANCHORS | set("""项目负责人 法定代表人 紧急联系人 签字人 填表人 教师 老师 医生 主任
经理 主管 校长 院长 班主任 公司负责人 组长 领导 审核人 批准人 制表人""".split())
HEADINGS = LABELS | set("""健康状况 身体状况 健康情况 学历 最高学历 学位 简历 个人简历 工作简历
工作经历 教育背景 教育经历 家庭成员 婚姻状况 专业 毕业院校 政治面貌 工作单位 单位名称
职务 职称 职业 特长 个人简介 与本人关系 备注 年龄 性别 民族 国籍 籍贯
请填写 请输入 请选择 填表说明 填写说明 见附件 必填 选填""".split())
PHOTO = re.compile(r"(?:小?[一二两12]寸|本人|近期)?(?:免冠|彩色)?(?:照|相)片(?:粘贴处)?")


def right(anchor, row):
    _, top, edge, bottom = anchor["bbox"]
    left, y, _, b = row["bbox"]
    height = max(1, bottom - top, b - y)
    return 0 <= left - edge <= 4 * height and min(bottom, b) - max(top, y) >= .55 * height


def below(anchor, row):
    left, top, _, bottom = anchor["bbox"]
    x, y, _, b = row["bbox"]
    height = max(1, bottom - top, b - y)
    return 0 <= y - bottom <= 1.25 * height and abs(left - x) <= .65 * height


def photo_fragments(rows, words):
    singles = [row for row in rows if re.fullmatch("[一-鿿12]", words[row["id"]])]
    parts = set()
    for vertical in (False, True):
        def axes(row):
            x, y, r, b = row["bbox"]
            return (y, x, b, r) if vertical else (x, y, r, b)

        ordered = sorted(singles, key=lambda row: axes(row)[0])
        for i, first in enumerate(ordered):
            chain = [first]
            for row in ordered[i + 1:]:
                x, y, r, b = axes(chain[-1])
                left, top, right_edge, bottom = axes(row)
                width, height = r - x, b - y
                if len(chain) == 8 or left - r > .8 * width:
                    break
                if (left - r < -.25 * width or abs(y + b - top - bottom) > .65 * height
                        or not .5 * width <= right_edge - left <= 1.8 * width
                        or not .5 * height <= bottom - top <= 1.8 * height):
                    continue
                chain.append(row)
                if PHOTO.fullmatch("".join(words[item["id"]] for item in chain)):
                    parts.update(item["id"] for item in chain)
    return parts


def filter_display(page, reviewed, people):
    rows = page["regions"]
    by_id = {row["id"]: row for row in rows}
    words = {key: surname.clean(row["text"]) for key, row in by_id.items()}
    direct = {d["id"] for d in page["display"]["detections"]}
    photos = photo_fragments(rows, words) | {k for k, word in words.items() if PHOTO.fullmatch(word)}
    headings = photos | {k for k, word in words.items() if word in HEADINGS}
    anchors = [row for row in rows if words[row["id"]] in ROLES]
    filled = {anchor["id"] for anchor in anchors if any(
        right(anchor, row) and expanded.match(row["text"])
        and row["id"] not in headings and words[row["id"]] not in ROLES for row in rows)}

    candidates = []
    for item in reviewed["detections"]:
        key = item["id"]
        row = by_id.get(key)
        if not row:
            candidates.append(item)
            continue
        context = any(right(anchor, row) or (anchor["id"] not in filled and below(anchor, row))
                      for anchor in anchors if anchor is not row)
        standalone = words[key] == surname.clean(item["text"])
        non_name_hit = any(hit["category"] not in ("person_name", "address") for hit in row.get("hits", []))
        remove_heading = (
            standalone and key in headings and not non_name_hit
            and item["detectionType"] in {"姓名", "疑似姓名", "地址", "疑似地址"}
            and (not context or key in photos)
            and not any(other is not row and other["id"] not in headings
                        and intersects(row["bbox"], other["bbox"]) for other in rows)
        )
        remove_weak = (weak(item) and not context and key not in direct and key not in people
                       and not row.get("hits"))
        if not (remove_heading or remove_weak):
            candidates.append(item)
    return dict(reviewed, detections=candidates)
