"""Optional sentence boundaries. Keep the original display box on uncertainty."""
import re
import unicodedata

import cv2
import numpy as np

from .forms import SURNAMES
from .local_mask import _clean, _width, propose
from .prose import ProseClassifier, ProseService, _STOP

_PERSON = re.compile(
    r"(?:^|[，,。:;；\s]|原告|被告为?|出租方|承租方|我是|我叫|邀请|联系|服用?)"
    r"([一-鿿]{2,3}?)(?=先生|女士|医生|先(?!生|后|前|进|行|导|天|期|决|祖|锋)|医开具)"
)
_INTRO = re.compile(r"(?:^|[，,。:;；\s])(?:我是|我叫)([一-鿿]{2,3})(?=[,，。;；])")
_LEAD = re.compile(r"(?:给你|寄至|称在|发往|前往|送往|送至|寄往|寄到|位于|住在|搬到|来自)")


def refine_inline(rows):
    for row in rows:
        text = unicodedata.normalize("NFKC", row["text"])
        hits = row["hits"]
        for h in hits:
            a,b = h["span"]
            if h["category"] == "address":
                m = _LEAD.match(text,a)
                if m and re.match(r"[一-鿿]{2,4}市",text[m.end():b]):
                    h["span"] = [m.end(),b]
        for pattern in (_PERSON, _INTRO):
            for m in pattern.finditer(text):
                name = m[1]
                if (name[0] not in SURNAMES or name in _STOP or name in
                        {"王者","工作人员","学生","老师","医生","顾客","会员","张先生","李先生","高三","金牌","金牌课","高管","高年级","马路","王子","孙子"}):
                    continue
                a,b = m.span(1)
                if any(h["category"]=="person_name" and h["span"][0]<b and h["span"][1]>a for h in hits):
                    continue
                hits.append(dict(category="person_name",span=[a,b],reason="句中自述、角色或称谓姓名候选"))
        row.update(rule_version="candidate-inline-017",sensitive_type=hits[0]["category"] if hits else None)
    return rows


class InlineClassifier(ProseClassifier):
    def __call__(self, regions):
        return refine_inline(super().__call__(regions))


def sentence_box(image,row,recognize):
    if len(row["hits"])!=1 or not .90<=row.get("confidence",0)<=1:
        return None
    hit=row["hits"][0]
    if hit["category"] not in {"person_name","phone","email","address","id_number"}:
        return None
    raw=row["text"]
    a,b=hit["span"]
    if (not 0<=a<b<=len(raw) or b-a<2 or a==0 and b==len(raw)
            or len(unicodedata.normalize("NFKC",raw))!=len(raw) or "\n" in raw):
        return None
    l,t,r,v=row["bbox"]
    h=v-t
    corners=row.get("corners")
    if (h<14 or r-l<3*h or (r-l)*h>1500000 or not corners
            or any(abs(corners[i][1]-corners[j][1])>.14*h for i,j in ((0,1),(2,3)))):
        return None
    gray=cv2.cvtColor(image[t:v,l:r],cv2.COLOR_BGR2GRAY)
    if np.median(gray)<145 or int(gray.max())-int(gray.min())<65:
        return None
    _,ink=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
    xs=np.flatnonzero(ink.any(axis=0))
    if len(xs)<10:
        return None
    pitch=(xs[-1]+1-xs[0])/_width(raw)
    if not .40*h<pitch<1.3*h:
        return None
    gaps=[int((x+y+1)//2) for x,y in zip(xs,xs[1:]) if y-x>=max(2,.06*h)]
    def edge(i):
        if i==0:
            return 0
        if i==len(raw):
            return r-l
        x=xs[0]+pitch*_width(raw[:i])
        z=min(gaps,key=lambda g:abs(g-x),default=None)
        return z if z is not None and abs(z-x)<.38*pitch else None
    left,right=edge(a),edge(b)
    if left is None or right is None or right-left<h*.65:
        return None
    try:
        s,confidence=recognize(image[t:v,l+left:l+right].copy())
        if .96<=confidence<=1 and _clean(s)==_clean(raw[a:b]):
            pad=max(2,round(.20*h))
            return [max(l,l+left-pad),t,min(r,l+right+pad),v]
    except Exception:
        return None
    return None


class InlineService(ProseService):
    classifier_type=InlineClassifier

    def detect_bgr(self,bgr,*,sensitive_only=True):
        result=super().detect_bgr(bgr,sensitive_only=sensitive_only)
        index={r["id"]:r for r in result["regions"]}
        for item in result["display"]["detections"]:
            row=index[item["id"]]
            if not row["hits"] or item["bbox"]!=row["bbox"] or propose(bgr,row):
                continue
            box=sentence_box(bgr,row,self.recognize)
            if box and box!=row["bbox"]:
                item["bbox"]=box
                item["matchReason"]+="；句中局部复识通过"
        return result
