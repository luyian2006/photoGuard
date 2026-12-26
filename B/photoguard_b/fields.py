"""Optional field-level privacy cues. Never infer that a document is valid."""
import re
import unicodedata

from . import rules
from .enhanced import aligned_boxes, normalize, is_name_value
from .forms import FormClassifier, OTHER

_ID = re.compile(r"(?:居民身份证号(?:码)?|身份证号(?:码)?|公民身份号码|证件号(?:码)?|护照号码?)(?:idno\.?)?")
_NAME = re.compile(r"(?:[一-鿿]{1,8}姓名|紧急(?:情况)?联系人|联络人|联系人员)")
_ADDRESS = re.compile(r"(?:原户籍|户口|现居住|实际居住|家庭通讯|户籍所在地|常住|现居|户籍)地址")
_STATUS = {"未提供", "未登记", "不适用", "未填", "无记录", "待确认", "待填写", "无需填写",
           "暂未提供", "请填写", "待核实", "未填写", "无需填报", "暂缺", "暂无资料"}
_NOT_NAMES = OTHER | _STATUS | {"签章", "签名处", "姓名栏", "负责人"}
_INSTRUCTION = re.compile(r"(?:(?:暂未|尚未|未|待)(?:录入|登记|确认|补充|提交|签名|审核|填写|核实|填报|提供)|"
                          r"请(?:签名|填写|填入|签字|补充)|无(?:信息|记录|资料))")
_HEADER = re.compile(r"(?:与本人关系|与申请人关系|(?:工作或学习|工作|学习|所在)单位|"
                     r"(?:公民)?身份(?:身份|证)?号码?|证件号码?|证件类型|身份证明名称|"
                     r"legalentityname(?:inenglish|inchinese)?|namein(?:english|chinese))")
_PLACEHOLDER = re.compile(r"(?:[省市区县镇乡村](?:\([省市区县镇乡村、,自治区]+\))?|\([省市区县镇乡村、,自治区]+\))")


def _next(i, boxes):
    _, y, right, bottom = boxes[i]
    h = max(1, bottom-y)
    options = []
    for j, (l, t, _, b) in enumerate(boxes):
        if j == i or not -.1*h <= l-right <= 6*h:
            continue
        if min(bottom, b)-max(y, t) >= .48*min(h, max(1, b-t)):
            options.append((l, abs(t+b-y-bottom), j))
    return min(options)[2] if options else None


def _document(label, value):
    # A valid checksum is still required by the standalone identity rule.
    compact = re.sub(r"[- ]", "", value)
    if _ID.fullmatch(label) or label.endswith("]证件号码"):
        if re.fullmatch(r"[1-9][0-9]{15,16}[0-9x]", compact) and len(set(compact)) >= 4:
            return True
    if label.startswith("证件号码(") and "护照" in label and label.endswith(")"):
        return bool(re.fullmatch(r"[0-9]{8,10}", compact) and len(set(compact)) >= 4)
    return False


def _address(value):
    return (re.fullmatch(r"[一-鿿0-9a-z-]{5,50}", value)
            and re.search(r"[一-鿿]{2,}(?:省|市|区|县|镇|街道|路|村)", value)
            and not re.search("请填|填写|名称|范围|区域|地址|所属|行政区划|工作单位", value))


def _boundaries(row, text):
    # Only standalone labels can be suppressed. Never shrink the v1 display box.
    if _HEADER.fullmatch(text) or text in _STATUS or _INSTRUCTION.fullmatch(text):
        row["hits"][:] = [h for h in row["hits"] if h["category"] != "person_name"]
    if _PLACEHOLDER.fullmatch(text):
        row["hits"][:] = [h for h in row["hits"] if h["category"] != "address"]
    row["sensitive_type"] = row["hits"][0]["category"] if row["hits"] else None
    raw = unicodedata.normalize("NFKC", row["text"])
    for hit in row["hits"]:
        if hit["category"] != "address" or hit["span"] != [0, len(raw)]:
            continue
        for pattern in (r"\s*[省市区县]\([省市区县镇乡村、,自治区]+\)\s*:?\s*(\S.{1,})",
                        r"(.{2,}?)[省市区县]\([省市区县镇乡村、,自治区]+\)\s*"):
            m = re.fullmatch(pattern, raw)
            if m:
                hit["span"] = list(m.span(1))
                break


def refine_fields(rows):
    boxes = aligned_boxes(rows)
    texts = [normalize(r["text"]).strip("*:") for r in rows]

    def mark(j, category, reason, source):
        row = rows[j]
        if row["hits"]:
            return
        row["hits"].append(dict(category=category, reason=reason,
                                span=[0, len(unicodedata.normalize("NFKC", row["text"]))],
                                context_region_id=rows[source]["id"]))
        row["sensitive_type"] = category

    for i, label in enumerate(texts):
        rows[i]["rule_version"] = "candidate-fields-012d"
        _boundaries(rows[i], label)
        if re.fullmatch(r"[^@]+@[^@]+[.][a-z]", label):
            x, y, _, b = boxes[i]
            h = max(1, b-y)
            below = [(t, j) for j, (l, t, _, _) in enumerate(boxes)
                     if abs(l-x) < .55*h and b-.2*h <= t < b+.85*h]
            if below:
                j = min(below)[1]
                if (re.fullmatch("[a-z]{1,3}", texts[j])
                        and (label[-1]+texts[j]) in {"com", "org", "edu", "cn", "net", "gov"}
                        and rules.EMAIL.fullmatch(label+texts[j])):
                    mark(j, "email", "分行邮箱域名后缀", i)
                    mark(i, "email", "分行邮箱地址", j)
        if not re.search("证件|身份|姓名|联系人|联络人|联系人员|地址|护照", label):
            continue
        j = _next(i, boxes)
        if j is None:
            continue
        value = texts[j]
        if _document(label, value):
            mark(j, "id_number", "证件栏长数字候选，未确认号码有效性", i)
        elif (_NAME.fullmatch(label) and not re.fullmatch(rules.FIELDS["person_name"], label)
              and is_name_value(value) and value not in _NOT_NAMES and not _INSTRUCTION.fullmatch(value)
              and not value.endswith(("部门", "经理", "主管", "公司", "单位", "日期", "号码", "姓名", "电话", "地址"))):
            mark(j, "person_name", "同行姓名字段及短中文值", i)
        elif _ADDRESS.fullmatch(label) and _address(value):
            mark(j, "address", "户籍或居住地址栏及地名", i)
            x, y, _, bot = boxes[j]
            h = max(1, bot-y)
            below = [(t, k) for k, (l, t, _, _) in enumerate(boxes)
                     if abs(l-x) < .55*h and bot-.2*h <= t < bot+.65*h]
            if below:
                t, k = min(below)
                if _address(texts[k]) and not any(abs(top-t)<.45*h and left<x-h
                                                   for left, top, _, _ in boxes):
                    mark(k, "address", "同栏地址续行", i)
    return rows


class FieldClassifier(FormClassifier):
    def __call__(self, regions):
        return refine_fields(super().__call__(regions))
