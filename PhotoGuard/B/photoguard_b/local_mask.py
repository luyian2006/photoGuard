"""Opt-in local mask experiment. Never rewrite v1 regions or display boxes."""
from pathlib import Path
import os
import re
import unicodedata

import cv2
import numpy as np
from .fields import FieldClassifier
from .service import TextService

_LABELS = {
    "person_name": r"姓名|收件人?|联系人|收货人?|(?:given)?name|[中外]负责姓名",
    "phone": r"电话|\(电话\)|手机|手机号|手机号码|联系电话|联系方式|phone|mobile|(?:urgent)?tel[.]?",
    "email": r"邮箱|电子邮箱|电子邮件|e-?mail|邮箱地址",
    "address": r"地址|住址|通讯地址|家庭地址|家庭住址|联系地址|[省市区县]\([省市区县镇乡村、,自治区]+\)",
    "id_number": r"身份证号(?:码)?|公民身份号码|证件号码?",
}


def inline_fields(rows):
    """Only call on detached classifier output. Preserve unrelated hits."""
    for row in rows:
        row["rule_version"] = "candidate-mask-013c"
        text = unicodedata.normalize("NFKC", row["text"])
        m = re.fullmatch(r"(?:收[件货]|[中外]负责姓名)\s*:\s*([一-鿿]{2,4}(?:·[一-鿿]{1,4})?)", text)
        if (m and not row["hits"] and m[1] not in
                {"未知", "不详", "待定", "未填写", "未提供", "地址", "联系人", "收件人", "未签收", "已签收",
                 "已完成", "已收货", "未收货", "待收货", "仓库", "成功", "失败", "正常", "拒收", "本人签收"}):
            row["hits"].append(dict(category="person_name", reason="收件或负责人标签及姓名格式",
                                    span=list(m.span(1))))
            row["sensitive_type"] = "person_name"
    return rows


class LocalClassifier(FieldClassifier):
    def __call__(self, regions):
        return inline_fields(super().__call__(regions))


def _clean(text):
    return "".join(unicodedata.normalize("NFKC", text).split())


def _width(text):
    return sum(1 if unicodedata.east_asian_width(c) in ("W", "F") else
               .3 if c in "il.:, " else .56 for c in text)


def propose(image, row):
    """Return a cut and the expected suffix, or None to keep the full box."""
    if len(row["hits"]) != 1 or not .90 <= row.get("confidence", 0) <= 1:
        return None
    hit = row["hits"][0]
    pattern = _LABELS.get(hit["category"])
    raw = row["text"]
    text = unicodedata.normalize("NFKC", raw)
    start, end = hit["span"]
    if not pattern or len(raw) != len(text) or not 0 < start < end == len(text):
        return None
    if not re.fullmatch(pattern, _clean(text[:start]).rstrip(":").lower()):
        return None
    value = text[start:]
    if len(_clean(value)) < 2 or "\n" in text:
        return None
    l,t,r,b = row["bbox"]
    w,h = r-l,b-t
    if h < 14 or w < 2*h or w*h > 1500000:
        return None
    corners = row.get("corners")
    if not corners or any(abs(corners[i][1]-corners[j][1]) > .16*h
                          for i,j in ((0,1),(2,3))):
        return None
    gray = cv2.cvtColor(image[t:b,l:r], cv2.COLOR_BGR2GRAY)
    if np.median(gray) < 145 or int(gray.max())-int(gray.min()) < 65:
        return None
    _, ink = cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    occupied = np.flatnonzero(ink.any(axis=0))
    if len(occupied) < 8:
        return None
    pitch = (occupied[-1]+1-occupied[0])/_width(raw)
    if not .42*h < pitch < 1.3*h:
        return None
    estimate = occupied[0]+pitch*_width(raw[:start])
    # Pick a clear gap near the label boundary, biased toward the label.
    gaps = [(a+1,z) for a,z in zip(occupied,occupied[1:])
            if z-a >= max(3,.10*h) and estimate-.70*h <= (a+1+z)/2 <= estimate+.22*h]
    if not gaps:
        return None
    a,z = min(gaps,key=lambda g:abs((g[0]+g[1])/2-estimate+.19*h)-.27*(g[1]-g[0]))
    cut = l+int(min((a+z)//2, estimate-.19*h))
    if cut-l < .65*h or r-cut < .65*h:
        return None
    return cut, value


class LocalRecognizer:
    """Load the existing PP-OCRv5 recognition weights only on first use."""
    def __init__(self):
        self.model = None

    def __call__(self, crop):
        if self.model is None:
            root = Path(__file__).resolve().parents[1]/"models/paddlex"
            name = "PP-OCRv5_mobile_rec"
            weights = Path(__file__).resolve().parents[1] / "pretrained" / name
            if not (weights/"inference.pdiparams").is_file():
                raise FileNotFoundError(weights)
            os.environ.setdefault("PADDLE_PDX_CACHE_HOME",str(root))
            os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK","True")
            from paddleocr import TextRecognition
            self.model = TextRecognition(model_name=name,model_dir=str(weights),
                                         device="cpu",enable_mkldnn=False,cpu_threads=4)
        result = next(iter(self.model.predict(crop)))
        return result["rec_text"],float(result["rec_score"])


def local_mask(image, regions, selected_ids, recognize):
    """Build a uint8 mask for selected IDs. Verification failure retains the full box."""
    selected = set(selected_ids)
    index = {q["id"]:q for q in regions}
    if len(index) != len(regions) or not selected.issubset(index):
        raise ValueError("Unknown or duplicate region IDs")
    height,width = image.shape[:2]
    mask = np.zeros((height,width),dtype=np.uint8)
    decisions = {}
    for key in sorted(selected):
        row = index[key]
        l,t,r,b = row["bbox"]
        if not (0<=l<r<=width and 0<=t<b<=height):
            raise ValueError("Invalid bbox")
        reason = "full"
        candidate = propose(image,row)
        if candidate:
            cut,value = candidate
            try:
                actual,score = recognize(image[t:b,cut:r].copy())
                if .95 <= score <= 1 and _clean(actual) == _clean(value):
                    l = cut
                    reason = "verified"
                else:
                    reason = "mismatch"
            except Exception:
                reason = "unavailable"
        mask[t:b,l:r] = 255
        decisions[key] = dict(bbox=[l,t,r,b],reason=reason)
    return mask,decisions


class LocalDisplayService(TextService):
    """Opt-in display selections only. Raw OCR geometry stays image-local and intact."""

    classifier_type = LocalClassifier

    def __init__(self, model, *, recognize=None, **kwargs):
        super().__init__(classify=self.classifier_type(model), **kwargs)
        self.recognize = LocalRecognizer() if recognize is None else recognize

    def detect_bgr(self, bgr, *, sensitive_only=True):
        result = super().detect_bgr(bgr, sensitive_only=sensitive_only)
        regions = result["regions"]
        selected = [r["id"] for r in regions if r["hits"]]
        if not selected:
            return result
        _, decisions = local_mask(bgr, regions, selected, self.recognize)
        for item in result["display"]["detections"]:
            decision = decisions.get(item["id"])
            if decision and decision["reason"] == "verified":
                item["bbox"] = decision["bbox"]
                item["matchReason"] += "；局部复识通过，仅遮挡字段值"
        return result
