"""Local C-compatible review proposals. Keep original B region hits for audit."""

from pathlib import Path
import json, re, unicodedata, math
from .shape import predict

MODEL = json.loads(Path(__file__).with_name("shape.json").read_bytes())
LABEL = {"address": "地址", "person_name": "姓名", "id_number": "证件号码"}
FIELD = re.compile(
    r"^(?:姓名|名字|住址|地址|通讯地址|现住址|(?:full\s+)?name\b(?:\s+on\s+(?:the\s+)?card\b)?|(?:street\s+|home\s+)?address\b)",
    re.I,
)
STOP = re.compile(
    r"^(?:id\b|card\b|date\b|phone|email|birth|gender|nationality|sex\b|公民|身份证|证件|出生|性别|民族|电话|邮箱)",
    re.I,
)


def proposals(result, mode="layout", pad=0.6):
    if mode not in ("017", "layout", "model", "hybrid") or not 0 <= pad <= 1:
        raise ValueError("Invalid proposal settings")
    display = result["display"]
    width, height = (display["image"][k] for k in ("width", "height"))
    rows = result["regions"]
    selected = {d["id"]: dict(d) for d in display["detections"]}

    def add(row, c, reason):
        if row["id"] in selected:
            return
        d = {k: row[k] for k in ("id", "category", "text", "bbox")}
        selected[d["id"]] = dict(
            d, detectionType=LABEL[c], matchReason=reason + "，请复核"
        )

    if mode in ("layout", "hybrid"):
        anchors = []
        for row in rows:
            s = unicodedata.normalize("NFKC", row["text"]).strip()
            if re.search(r"(?<!\d)(?:\d[ -]?){11,24}[\dXx](?!\d)", s) or (
                re.search(r"(?:id\s*(?:number|no)|证件号|身份证)", s, re.I)
                and sum(map(str.isdigit, s)) >= 5
            ):
                add(row, "id_number", "长号码或证件字段")
            m = FIELD.match(s)
            if not m:
                continue
            c = "address" if re.search("址|address", m[0], re.I) else "person_name"
            inline = bool(s[m.end() :].strip(" :.-*"))
            if inline:
                add(row, c, "字段和值同一行")
            if c == "address" or not inline:
                anchors.append((row, c, inline))
        for anchor, c, inline in anchors:
            l, t, r, b = anchor["bbox"]
            h = b - t
            if h <= 0:
                continue
            for row in rows:
                if row is anchor:
                    continue
                x, y, u, v = row["bbox"]
                dy = (y + v - t - b) / 2 / h
                same = (
                    not anchor["text"].strip().endswith("*")
                    and abs(dy) < 0.55
                    and r - 0.6 * h <= x <= r + 4 * h
                )
                below = 0.55 <= dy <= (
                    2.9 if c == "address" else 2.4
                ) and l - h <= x <= max(r, l + 7 * h)
                if not (same or below) or not 0.38 * h < v - y < 2.4 * h:
                    continue
                s = row["text"].strip().lstrip(":：").strip()
                if STOP.match(s) or FIELD.match(s) or ":" in s or "：" in s:
                    continue
                if sum(map(str.isalnum, s)) >= 2:
                    add(row, c, "字段相邻值或续行")
    if mode in ("model", "hybrid"):
        for row in rows:
            c = predict(row["text"], MODEL)
            if c:
                add(row, c, "字符形态模型推测")
    for d in selected.values():
        x, y, r, b = d["bbox"]
        p = math.ceil((b - y) * pad)
        d["bbox"] = [
            max(0, x - min(p, math.ceil(0.32 * (b - y)))),
            max(0, y - p),
            min(width, r + p),
            min(height, b + p),
        ]
    return dict(image=display["image"], detections=list(selected.values()))


def detect_for_c(service, source, mode="layout", pad=0.6):
    return proposals(service.detect_for_c(source), mode, pad)
