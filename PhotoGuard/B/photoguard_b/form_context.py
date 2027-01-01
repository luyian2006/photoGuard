"""Optional form evidence on top of the local mask classifier."""
import re
import unicodedata

from .enhanced import aligned_boxes, normalize
from .fields import _next, _INSTRUCTION, _STATUS
from .local_mask import LocalClassifier, LocalDisplayService
from .forms import KIN

_HEADER = re.compile(r"年龄|政治面貌|培训岗位|工作岗位|岗位名称|文化程度|婚姻状况|"
                     r"(?:申请人)?姓名(?:及|和)(?:家庭|通讯|联系)?地址")
_EMBEDDED = re.compile(r"(?:^|[)】\s])[*＊]?(?:[一-鿿]{1,12})?姓名\s*[:\s]\s*"
                       r"([一-鿿]{2,4}?)(?=\s*(?:身份证号|证件号码|联系电话|性别|$))")
_ADDRESS = re.compile(r"(?:原户籍|户籍|现住|现居住|家庭|通讯|联系)?地址")
_NUMBER = re.compile(r"身份证号(?:码)?|证件号码?|公民身份号码")
_PLACE = re.compile(r"[一-鿿]{2,}(?:省|市|区|县|镇|乡|村|路|街道)")
_TAIL = re.compile(r"(?:[一-鿿]{0,9}(?:路|街|巷|道|村|弄))?[0-9]{1,5}号(?:[0-9一-鿿]{1,8})?")


def _below(j, boxes):
    x, y, _, b = boxes[j]
    h = max(1, b-y)
    options = [(t, k) for k, (l, t, _, _) in enumerate(boxes)
               if abs(l-x) < .55*h and b-.25*h <= t <= b+.62*h]
    return min(options)[1] if options else None


def refine_context(rows):
    boxes = aligned_boxes(rows)
    raw = [unicodedata.normalize("NFKC", r["text"]) for r in rows]
    texts = [normalize(s).strip("*:") for s in raw]

    def mark(i, category, reason, span=None):
        if not rows[i]["hits"]:
            rows[i]["hits"].append(dict(category=category, reason=reason,
                                        span=list(span or (0, len(raw[i])))))

    for i, s in enumerate(texts):
        if _HEADER.fullmatch(s) or re.fullmatch(r"[一-鿿]{0,10}姓名:(?:待填写|请填写|未提供|待确认)", s):
            rows[i]["hits"][:] = [h for h in rows[i]["hits"] if h["category"] != "person_name"]
            continue
        m = _EMBEDDED.search(raw[i]) or re.search(
            r"(?:监护人?\)|监护人|父亲|母亲)姓名\s*:?\s*([一-鿿]{1,4}?)\s*(?:身份证号|份证号)", raw[i])
        if (m and not _INSTRUCTION.fullmatch(m[1]) and m[1] not in _STATUS
                and not _HEADER.fullmatch(m[1]) and m[1] not in {"姓名", "未知", "不详", "签字", "地址"}):
            mark(i, "person_name", "表单内嵌姓名及字段边界", m.span(1))
        if re.fullmatch(r"(?:身份证号(?:码)?|证件号码?):[0-9]{6,12}□[0-9]{5,11}[0-9x]", s):
            mark(i, "id_number", "证件栏存在识别缺字，未验证号码")
        if s == "姓名":
            x,y,u,v = boxes[i]
            h = max(1,v-y)
            age = [k for k,(_,top,_,_) in enumerate(boxes)
                   if texts[k]=="年龄" and abs(top-y)<.55*h]
            if len(age)==1:
                ax,_,ar,_ = boxes[age[0]]
                for n,(l,t,r,bot) in enumerate(boxes):
                    if not (v <= t <= v+2*h and abs(l+r-x-u)<2*h):
                        continue
                    if (re.fullmatch("[一-鿿]{2,4}",texts[n]) and texts[n] not in _STATUS
                            and not _HEADER.fullmatch(texts[n]) and not _INSTRUCTION.fullmatch(texts[n])
                            and any(abs(left+end-ax-ar)<2*h and abs(top-t)<.55*h
                                    and re.fullmatch("[1-9][0-9]?",texts[k])
                                    for k,(left,top,end,_) in enumerate(boxes))):
                        mark(n,"person_name","姓名列与同行年龄数值对齐")
        if s == "姓名" or _ADDRESS.fullmatch(s):
            x,y,u,v = boxes[i]
            h = max(1,v-y)
            if any(abs(top-y)<.5*h and texts[n] in {"与本人关系","关系","公民身份号码","公民身份身份号码","姓名"}
                   for n,(_,top,_,_) in enumerate(boxes) if n != i):
                for n,(l,t,r,bot) in enumerate(boxes):
                    if not (v <= t <= v+3*h and abs(l+r-x-u)<3*h):
                        continue
                    if not any(abs(top-t)<.55*h and texts[k] in KIN
                               for k,(_,top,_,_) in enumerate(boxes)):
                        continue
                    if s == "姓名" and re.fullmatch("[一-鿿]{2,4}", texts[n]) and texts[n] not in KIN | _STATUS and not _HEADER.fullmatch(texts[n]):
                        mark(n, "person_name", "姓名列与亲属关系同行")
                    elif s != "姓名" and len(texts[n]) >= 6 and _PLACE.search(texts[n]):
                        mark(n, "address", "亲属表地址列与地名")
        if not (_ADDRESS.fullmatch(s) or _NUMBER.fullmatch(s)):
            continue
        j = _next(i, boxes)
        if j is None:
            continue
        # A centered label may be closer to the last line of a wrapped value.
        left, top, _, bot = boxes[j]
        for n,(l,t,r,bottom) in enumerate(boxes):
            if (abs(l-left)<.4*(bot-top) and t<top and bottom>boxes[i][1]
                    and _below(n,boxes)==j and ((_NUMBER.fullmatch(s) and texts[n].isdigit())
                    or (_ADDRESS.fullmatch(s) and _PLACE.search(texts[n])))):
                j=n
                break
        a = texts[j]
        k = _below(j, boxes)
        tail = texts[k] if k is not None else ""
        if _NUMBER.fullmatch(s):
            if re.fullmatch(r"[1-9a-z][0-9]{14}", a) and len(set(a)) >= 4:
                mark(j, "id_number", "证件栏15位字符候选，未验证号码")
            if (re.fullmatch(r"[0-9]{10,17}", a) and re.fullmatch(r"[0-9]{0,7}[0-9x]", tail)
                    and len(a+tail) == 18 and len(set(a+tail)) >= 4):
                for n in (j,k):
                    mark(n, "id_number", "证件栏上下对齐且合计18位，未验证号码")
        elif k is not None and _PLACE.search(a) and not re.search("请填|示意|地址|名称", a):
            if _TAIL.fullmatch(tail) or re.fullmatch(r"(?:自治县|自治州|[一-鿿]{2,6}县)[一-鿿]{1,10}[镇村乡]",tail):
                for n in (j,k):
                    mark(n, "address", "地址栏的地名及换行门牌或乡镇")
    for row in rows:
        row.update(rule_version="candidate-form-015c", sensitive_type=row["hits"][0]["category"] if row["hits"] else None)
    return rows


class FormContextClassifier(LocalClassifier):
    def __call__(self, regions):
        return refine_context(super().__call__(regions))


class FormContextService(LocalDisplayService):
    classifier_type = FormContextClassifier
