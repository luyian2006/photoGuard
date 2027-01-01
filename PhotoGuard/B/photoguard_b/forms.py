"""Optional form cues over existing v1 regions, without changing OCR output."""
import re
import unicodedata

from .context import ContextClassifier, TITLES
from .enhanced import aligned_boxes, is_name_value, normalize, NAME_HEADERS, ADDRESS_HEADERS

ROLES = NAME_HEADERS | {"负责人", "申请人", "联系人", "经办人", "监护人", "收件人", "项目负责人"}
LOCATIONS = ADDRESS_HEADERS | {"户籍地址", "详细地址", "户口所在地详细地址", "现居住地址",
                               "家庭地址", "户籍所在地", "现住址", "工作单位地址"}
KIN = {"父亲", "母亲", "父子", "母子", "父女", "母女", "配偶", "兄弟", "姐妹", "夫妻", "兄妹", "姐弟"}
OTHER = TITLES | ROLES | LOCATIONS | KIN | {"关系", "备注", "合计", "小计", "签名", "签字", "日期",
                                        "计划", "时间", "内容", "说明", "联系电话", "未填写", "保密",
                                        "市场", "行政", "人事", "技术", "财务", "后勤", "运营", "法务",
                                        "会计", "设计", "营销", "经理", "主管", "顾问", "客服", "秘书"}
# Require surname evidence for extra guesses, never filter the existing hits.
SURNAMES = frozenset(
    "王李张刘陈杨黄赵吴周徐孙马朱胡郭何林高罗郑梁谢宋唐许韩冯邓曹彭曾肖萧田董潘袁蔡蒋"
    "余于杜叶程魏苏吕丁任卢姚沈钟姜崔谭陆范汪廖石金韦贾夏付傅方白邹孟熊秦邱江尹薛闫"
    "阎段雷侯龙史陶黎贺顾毛郝龚邵万钱严洪武莫孔汤向常安聂温庄章鲁葛伍赖文欧乔易"
)


def _names(i, texts, boxes, anchors):
    x, y, right, bottom = boxes[i]
    h = max(1, bottom-y)
    mid = (x+right)/2
    if not any(j != i and texts[j] and abs(t-y) < .65*h and abs(l-x) > h
               for j, (l, t, _, _) in enumerate(boxes)):
        return
    column = []
    last = bottom
    for j in sorted(range(len(boxes)), key=lambda k: boxes[k][1]):
        l, t, r, b = boxes[j]
        if t < bottom-.15*h or abs((l+r)/2-mid) > 1.8*h:
            continue
        if t-last > 4*h or t-bottom > 25*h:
            break
        s = texts[j]
        if (not is_name_value(s) or s in OTHER
                or s.endswith(("公司", "部门", "中心", "科室", "小组", "部", "时间", "日期", "员", "师", "经理"))
                or (j not in anchors and s[0] not in SURNAMES)):
            break
        peers = [k for k, (left, top, end, _) in enumerate(boxes)
                 if abs(top-t) < .65*(b-t) and (end < l or left > r)]
        if not peers:
            break
        if texts[i] in NAME_HEADERS and any(texts[k] in KIN and 0 < l-boxes[k][2] < 6*h for k in peers):
            yield j
        if column and t < last-.25*h:
            break
        column.append(j)
        last = b
    if len(column) >= 2 and anchors.intersection(column):
        # Do not extrapolate into a trailing list of jobs or departments.
        last_anchor = max(k for k, j in enumerate(column) if j in anchors)
        confirmed = {texts[j] for j in column[:last_anchor+1]}
        for j in column:
            if texts[j] not in confirmed:
                break
            yield j


def _addresses(i, texts, boxes):
    _, y, right, bottom = boxes[i]
    h = max(1, bottom-y)
    for j in sorted(range(len(boxes)), key=lambda k: boxes[k][0]):
        l, t, r, b = boxes[j]
        if l < right-.1*h or min(bottom,b)-max(y,t) < .6*min(h,b-t):
            continue
        s = texts[j]
        if l-right > 5*h or s in OTHER or not re.fullmatch(r"[一-鿿a-z0-9()、,.-]{4,60}", s):
            break
        if s.endswith(("区域", "范围", "名称", "部门")):
            break
        if not (re.search(r"[省市区县镇村路街巷乡道]", s) and
                re.search(r"[一-鿿]{2,}(?:省|市|县|区|街道|街|路|镇|村)|[0-9]+号|自治", s)):
            break
        yield j
        right = r


def refine_forms(rows):
    boxes = aligned_boxes(rows)
    texts = [normalize(r["text"]).strip(":") for r in rows]
    anchors = {i for i, r in enumerate(rows) if any(h["category"] == "person_name" for h in r["hits"])}
    for i, label in enumerate(texts):
        if label in ROLES:
            targets = _names(i, texts, boxes, anchors)
            category, reason = "person_name", "表单姓名列及相邻行或亲属关系"
        elif label in LOCATIONS:
            targets = _addresses(i, texts, boxes)
            category, reason = "address", "表单地址标签及同行地名特征"
        else:
            continue
        for j in targets:
            row = rows[j]
            if not row["hits"]:
                row["hits"].append(dict(category=category, reason=reason,
                                        span=[0, len(unicodedata.normalize("NFKC", row["text"]))],
                                        context_region_id=rows[i]["id"]))
                row["sensitive_type"] = category
    for row in rows:
        row["rule_version"] = "candidate-forms-011c"
    return rows


class FormClassifier(ContextClassifier):
    def __call__(self, regions):
        return refine_forms(super().__call__(regions))
