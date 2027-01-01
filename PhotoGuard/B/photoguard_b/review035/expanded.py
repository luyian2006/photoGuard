"""Keep every 025 detection. Never use a stop word to veto a surname."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
from . import surname as prev
from .surname import clean, HAN

NAMES = frozenset((ROOT / "surnames.txt").read_text("utf8").splitlines())
assert NAMES.issuperset(prev.ALL | prev.COMPOUND)
SINGLE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def match(text, mode="026"):
    s = clean(text)
    if mode == "025":
        return prev.match(text)
    if mode not in ("unfiltered", "expanded", "split", "026"):
        raise ValueError(mode)
    names = prev.ALL | prev.COMPOUND if mode == "unfiltered" else NAMES
    return bool(HAN.fullmatch(s) and (s[0] in names or s[:2] in names))


def fragments(rows, extend=False):
    # Only join single Han glyphs of similar size with a short gap on the same axis.
    chars = [r for r in rows if SINGLE.fullmatch(clean(r["text"]))]
    for vertical in (True, False):

        def coords(row):
            x, y, r, b = row["bbox"]
            return (y, x, b, r) if vertical else (x, y, r, b)

        ordered = sorted(chars, key=lambda r: coords(r)[0])
        links = {}
        for i, a in enumerate(ordered):
            l, t, r, b = coords(a)
            span = max(1, r - l)
            width = max(1, b - t)
            for z in ordered[i + 1 :]:
                x, y, u, v = coords(z)
                if x - r > 0.8 * span:
                    break
                if x - r < -0.25 * span or abs(y + v - t - b) > 0.7 * width:
                    continue
                if (
                    0.5 * span <= u - x <= 1.8 * span
                    and 0.5 * width <= v - y <= 1.8 * width
                ):
                    links[a["id"]] = z
                    break
        for row in ordered:
            chain = [row]
            while len(chain) < 4 and chain[-1]["id"] in links:
                chain.append(links[chain[-1]["id"]])
            if len(chain) >= 2 and (
                match("".join(clean(z["text"]) for z in chain))
                or (
                    extend
                    and len(chain) > 2
                    and match("".join(clean(z["text"]) for z in chain[1:]))
                )
            ):
                yield from chain


def propose(page, mode="026"):
    base = prev.propose(page)
    if mode == "025":
        return base
    selected = {d["id"]: d for d in base["detections"]}
    w, h = (base["image"][k] for k in ("width", "height"))
    pieces = (
        {r["id"] for r in fragments(page["regions"], mode == "026")}
        if mode in ("split", "026")
        else set()
    )
    for row in page["regions"]:
        k = row["id"]
        s = clean(row["text"])
        role = (
            mode == "026"
            and re.fullmatch(r"[一-鿿]{1,4}人[:：]?[一-鿿]{2,4}", s)
            and any(
                match(s[i + 1 :].lstrip(":：")) for i, c in enumerate(s) if c == "人"
            )
        )
        if k in selected:
            if mode == "026" and (
                role
                or match(s)
                or any(hit["category"] == "person_name" for hit in row.get("hits", []))
            ):
                old = selected[k]
                l, t, u, v = old["bbox"]
                x, y, r, b = row["bbox"]
                pad = max(2, round(0.25 * (b - y)))
                box = [
                    max(0, min(l, x - pad)),
                    max(0, min(t, y - pad)),
                    min(w, max(u, r + pad)),
                    min(h, max(v, b + pad)),
                ]
                if box != old["bbox"]:
                    selected[k] = dict(
                        old,
                        bbox=box,
                        matchReason=old["matchReason"] + "；姓名候选扩至整行",
                    )
            continue
        split = k in pieces
        if not role and not split and not match(row["text"], mode):
            continue
        x, y, r, b = row["bbox"]
        p = max(2, round((b - y) * 0.25))
        reason = (
            "相邻单字可能组成姓名" if split else "短中文以姓氏开头，可能与普通词重合"
        )
        if role:
            reason = "角色称呼后可能有姓名"
        selected[k] = dict(
            id=k,
            category="text",
            bbox=[max(0, x - p), max(0, y - p), min(w, r + p), min(h, b + p)],
            text=row["text"],
            detectionType="疑似姓名",
            matchReason=reason + "，请人工确认",
        )
    return dict(base, detections=list(selected.values()))
