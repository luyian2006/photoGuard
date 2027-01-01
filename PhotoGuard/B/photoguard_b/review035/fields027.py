"""Local address and date review layers, preserving the full 026 display."""

import re, unicodedata
from pathlib import Path
from datetime import date

ROOT = Path(__file__).resolve().parent
from . import expanded

AREAS = frozenset((ROOT / "areas.txt").read_text("utf8").splitlines())
LENS = sorted({len(v) for v in AREAS})
LABEL = re.compile(
    r"地址|住址|户口|户籍|籍贯|住所|居住地|居住地址|收件地|通讯处|所在地|出生地|寄往|寄至|寄到|送至|送往|住在|邮寄至|streetaddress|homeaddress",
    re.I,
)
ROAD = re.compile(
    r"[一-鿿]{1,20}(?:省|自治州|自治区|街道|小区|大道|社区|胡同|弄堂|公寓|花园|幢|路|街|巷|村|镇|乡|县|市|区)[一-鿿A-Za-z0-9-]{1,30}(?:号|室|栋|单元|层|楼|座|幢|村|路|街|区|县|市|镇|巷|乡|里|小区|社区)|[一-鿿]{2,}(?:路|街|巷|镇|村|小区|胡同|大道|街道|社区|乡|县|市)(?:$|\d)|[0-9一二三四五六七八九十]+(?:号楼|单元|栋|楼|室|幢|弄|号院)|[一-鿿]{2,}\d+号|[A-Za-z]\d+座"
)
EN = re.compile(
    r"\b\d{1,6}\s+(?:[\w.-]+\s+){1,7}(?:st|street|rd|road|avenue|ave|lane|ln|drive|dr|blvd|boulevard|way|court|ct)\b",
    re.I,
)
BIRTH = re.compile(
    r"出生(?:日期|年月日?|时间)?|生日|生辰|dateofbirth|dob\b|birthday", re.I
)
YEAR = r"(?:18|19|20|21)\d{2}"
MONTH = r"(?:0?[1-9]|1[0-2])"
DAY = r"(?:0?[1-9]|[12]\d|3[01])"
YMD = re.compile(
    r"(?<!\d)"
    + YEAR
    + r"[-./年]"
    + MONTH
    + r"(?!\d)(?:月|[-./])?(?:"
    + DAY
    + r"[日号]?)?"
)
DMY = re.compile(r"(?<!\d)" + DAY + r"[./-]" + DAY + r"[./-]" + YEAR + r"(?!\d)")
COMPACT = re.compile(r"(?<!\d)(" + YEAR + r")(\d\d)(\d\d)(?!\d)")
MD = re.compile(r"(?<!\d)" + MONTH + "月" + DAY + "[日号]")
CN_DATE = re.compile(r"[零〇○一二三四五六七八九]{4}年[零〇一二三四五六七八九十]{1,3}月")
SPLIT = re.compile(YEAR + r"[-./年]" + MONTH + r"[月./-]$")


def clean(s):
    return "".join(unicodedata.normalize("NFKC", s).split())


def region(s):
    return any(
        s[i : i + n] in AREAS
        for n in LENS
        if n <= len(s)
        for i in range(len(s) - n + 1)
    )


def address_reason(text, dictionary=True):
    s = clean(text)
    if LABEL.search(s) and len(LABEL.sub("", s).strip(":")) >= 2:
        return "地址相关字段"
    if ROAD.search(s) or EN.search(unicodedata.normalize("NFKC", text)):
        return "街路、楼栋或门牌结构"
    if dictionary and region(s):
        return "省市区地名"


def date_reason(text):
    s = clean(text)
    if YMD.search(s) or DMY.search(s) or MD.search(s) or CN_DATE.search(s):
        return "日期或年月格式"
    for m in COMPACT.finditer(s):
        try:
            date(*map(int, m.groups()))
        except ValueError:
            continue
        return "连续八位日期"
    if BIRTH.search(s) and re.search(r"\d{2}", s):
        return "出生日期字段"


def neighbor(a, z, same=False):
    x, y, r, b = a["bbox"]
    l, t, u, v = z["bbox"]
    h = max(1, b - y)
    if not 0.35 * h < v - t < 2.5 * h:
        return False
    if same:
        return abs(t + v - y - b) < 1.1 * h and r - 0.4 * h <= l <= r + 7 * h
    return -0.3 * h <= t - b <= 1.65 * h and x - 1.5 * h <= l <= max(x + 5 * h, r)


def reasons(rows, mode, links=None):
    addr = mode in ("structure", "address", "both")
    dates = mode in ("date_inline", "date", "both")
    hits = {}

    def add(row, kind, why):
        hits.setdefault(row["id"], {})[kind] = why

    for row in rows:
        s = clean(row["text"])
        if addr:
            why = address_reason(row["text"], mode != "structure")
            if why:
                add(row, "疑似地址", why)
        if dates:
            why = date_reason(s)
            if why:
                add(row, "疑似日期", why)
        anchor = addr and LABEL.search(s) and len(s) <= 16
        birth = mode in ("date", "both") and BIRTH.search(s)
        split = mode in ("date", "both") and SPLIT.search(s)
        if not (anchor or birth or split):
            continue
        for z in rows:
            if z is row or not (neighbor(row, z) or neighbor(row, z, True)):
                continue
            value = clean(z["text"]).strip(":")
            if anchor and re.search(r"[一-鿿A-Za-z0-9]{2}", value) and ":" not in value:
                add(z, "疑似地址", "地址标签相邻值或续行")
            if split and re.fullmatch(DAY + r"[日号]?", value):
                add(z, "疑似日期", "跨行日期日数")
                if links is not None:
                    links.append((row["id"], z["id"]))
            if birth and re.search(r"\d{2}", value):
                add(z, "疑似日期", "出生标签相邻数字")
    return hits


def propose(page, mode="both"):
    if mode not in ("026", "structure", "address", "date_inline", "date", "both"):
        raise ValueError(mode)
    base = expanded.propose(page)
    if mode == "026":
        return base
    picks = {d["id"]: d for d in base["detections"]}
    links = []
    hits = reasons(page["regions"], mode, links)
    w, h = (base["image"][k] for k in ("width", "height"))
    for row in page["regions"]:
        k = row["id"]
        if k not in hits:
            continue
        x, y, r, b = row["bbox"]
        pad = max(2, round(0.35 * (b - y)))
        old = picks.get(k)
        l, t, u, v = old["bbox"] if old else row["bbox"]
        box = [
            max(0, min(l, x - pad)),
            max(0, min(t, y - pad)),
            min(w, max(u, r + pad)),
            min(h, max(v, b + pad)),
        ]
        types = [old["detectionType"]] if old else []
        why = [old["matchReason"]] if old else []
        picks[k] = dict(
            id=k,
            category="text",
            text=row["text"],
            bbox=box,
            detectionType="、".join(dict.fromkeys(types + list(hits[k]))),
            matchReason="；".join(why + list(hits[k].values()) + ["请复核整行"]),
        )
    # Cover the gap and the full width of both lines without minting new OCR IDs.
    for first, last in links:
        if first not in picks or last not in picks:
            continue
        a, b = picks[first], picks[last]
        l, t, r, v = a["bbox"]
        x, y, u, z = b["bbox"]
        if y > t:
            b["bbox"] = [min(l, x), min(y, v), max(r, u), z]
        else:
            b["bbox"] = [min(l, x), min(t, y), max(r, u), max(z, v)]
        b["matchReason"] += "；补齐跨行日期范围"
    return dict(base, detections=list(picks.values()))
