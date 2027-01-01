"""Bounded inline cues for Chinese messages. All offsets refer to NFKC text."""
import re
import unicodedata

from .form_context import FormContextClassifier
from .forms import SURNAMES, OTHER
from .local_mask import LocalDisplayService

_TITLE = re.compile(r"先生|女士|小姐")
_LEAD = re.compile(r"(?:尊敬的|亲爱的|我叫|我是|您是|姓名|原告|被告|联系人|客户|邀请|请问|收件人|患者|欢迎|通知|租户|租人|致|由|向|给|与|为|是|和)\s*[:：]?\s*$")
_STOP = OTHER | {"各位", "这位", "一位", "那位", "男士", "尊敬的", "亲爱的", "您好", "你好",
                 "所有", "各位来宾", "欢迎", "称呼", "客户", "诸位", "各位嘉宾", "广大", "全体", "每位"}
_ADDRESS = re.compile(
    r"[一-鿿]{2,4}市[一-鿿]{1,6}[区县][一-鿿0-9]{1,10}(?:街道|大道|街|路|巷|道)"
    r"[0-9]{1,5}号(?:[0-9]{1,4}[栋幢楼])?(?:[0-9]{1,3}单元)?(?:[0-9]{1,5}室)?")
_DOCUMENT = re.compile(r"(?:身份证(?:件)?(?:号码?)?|公民身份号码|证件号码)\s*(?:是|为|:)?\s*"
                       r"([1-9][0-9]{16}[0-9xX])(?![a-zA-Z0-9])")
_LANDLINE = re.compile(r"(?:电话|热线|座机|致电|联系方式|联系我|拨打)\s*(?:是|为|:)?\s*"
                       r"(0[1-9][0-9]{1,2}[- ][0-9]{7,8})(?![0-9])")


def _names(s):
    for title in _TITLE.finditer(s):
        end = len(s[:title.start()].rstrip())
        for n in (4,3,2):
            start = end-n
            if start < 0:
                continue
            name = s[start:end]
            if not re.fullmatch("[一-鿿]{2,4}", name) or name in _STOP:
                continue
            boundary = not start or not s[start-1].isalnum() or _LEAD.search(s[:start])
            if (not boundary or name in {"顾客","患者","招聘者","一名","华为","用户","会员","同事","朋友"}
                    or name.endswith(("先生","小姐","女士")) or name.startswith(("您是","我是","我叫"))
                    or (name[0] not in SURNAMES and not re.search(r"(?:尊敬的|亲爱的|姓名|我叫|我是|您是|联系人)\s*:?\s*$",s[:start]))):
                continue
            if n==4 and not name.startswith(("欧阳","司马","诸葛","上官","东方","夏侯","皇甫")):
                continue
            yield start,end
            break


def refine_prose(rows):
    for row in rows:
        text = unicodedata.normalize("NFKC", row["text"])
        def add(category, span, reason):
            a,b = span
            if any(h["category"] == category and h["span"][0] <= a and h["span"][1] >= b
                   for h in row["hits"]):
                return
            row["hits"].append(dict(category=category,span=list(span),reason=reason))
        for span in _names(text):
            add("person_name",span,"中文姓名和称谓上下文")
        for m in _ADDRESS.finditer(text):
            # Exclude leading prose that the bounded city expression may consume.
            start=m.start()
            for prefix in ("地址是","地址为","址是","址为","点为","住于","送至","位于","住在","寄到","送到","来自","住址","地址","在"):
                if text.startswith(prefix,start) and text.index("市",start)-start-len(prefix)>=2:
                    start+=len(prefix)
                    break
            add("address",(start,m.end()),"市区街道与门牌号组合")
        for m in _DOCUMENT.finditer(text):
            if len(set(m[1]))>=4:
                add("id_number",m.span(1),"正文证件标签与18位候选，未验证号码")
        for m in _LANDLINE.finditer(text):
            add("phone",m.span(1),"联系电话上下文及固定电话区号")
        row.update(rule_version="candidate-prose-016b",sensitive_type=row["hits"][0]["category"] if row["hits"] else None)
    return rows


class ProseClassifier(FormContextClassifier):
    def __call__(self, regions):
        return refine_prose(super().__call__(regions))


class ProseService(LocalDisplayService):
    classifier_type = ProseClassifier

    def detect_bgr(self, bgr, *, sensitive_only=True):
        result = super().detect_bgr(bgr, sensitive_only=sensitive_only)
        for item in result["display"]["detections"]:
            if "固定电话区号" in (item["matchReason"] or ""):
                item["detectionType"] = item["detectionType"].replace("手机号", "联系电话")
        return result
