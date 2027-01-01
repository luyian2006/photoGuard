"""Additional review candidates only. Keep underlying OCR and the user's selection intact."""

import re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
from .phone import supplement
from .recall import proposals

RUN = re.compile(r"\d+")
STUDENT = re.compile(
    r"学[籍生]?号|考生号|准考证号|student\s*(?:id|no\.?|number)\b", re.I
)
DOC = re.compile(
    r"证件号|身份证|护照号|员工号|工号|编号|passport|id\s*(?:no\.?|number)\b", re.I
)
GROUPED = re.compile(r"(?<!\d)\d+(?:[ \t-]+\d+)*(?!\d)")


def classify(text, minimum=8, context=True):
    if not 4 <= minimum <= 19:
        raise ValueError("invalid minimum")
    s = unicodedata.normalize("NFKC", text)
    if context:
        for label, kind in [(STUDENT, "疑似学号或考号"), (DOC, "疑似证件号或编号")]:
            for m in label.finditer(s):
                value = GROUPED.match(s[m.end() :].lstrip(" :#-"))
                if value and 4 <= sum(map(str.isdecimal, value[0])) <= 19:
                    return kind, "编号标签附近有数字"
    if any(minimum <= len(m[0]) <= 19 for m in RUN.finditer(s)):
        return (
            "疑似敏感编号",
            f"行内连续 {minimum} 至 19 位数字，可能为学号、证件号或普通编号",
        )


def numeric(page, minimum=8, context=True, widen=True):
    base = supplement(page)
    picks = {d["id"]: d for d in base["display"]["detections"]}
    for row in page["regions"]:
        match = classify(row["text"], minimum, context)
        if not match:
            continue
        key = row["id"]
        if key in picks:
            # A previously narrowed mask can omit a second number in the same row.
            if widen and picks[key]["bbox"] != row["bbox"]:
                picks[key] = dict(
                    picks[key],
                    bbox=row["bbox"],
                    matchReason=picks[key]["matchReason"] + "；同一行含编号，整行复核",
                )
            continue
        kind, why = match
        picks[key] = dict(
            id=key,
            bbox=row["bbox"],
            category="text",
            text=row["text"],
            detectionType=kind,
            matchReason=why + "，请人工确认",
        )
    return dict(base, display=dict(base["display"], detections=list(picks.values())))


def review(page, minimum=8, context=True):
    return proposals(numeric(page, minimum, context), "hybrid", 0.6)
