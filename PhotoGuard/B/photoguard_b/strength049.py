"""The four cumulative selections measured in local experiment 056."""
import re
import unicodedata

from .review035 import columns, expanded, mixed
from .review044 import context
from .review044.filters import COMMON, FIELD
from .review044.proposals import norm
from .review044.scoped import HEADINGS, ROLES, below, right


LEVELS = (("explicit", "明确字段"), ("field", "字段语境"),
          ("ner", "人名补充"), ("recall", "优先防漏"))
DIRECT_VALUES = {"phone", "email", "id_number", "bank_account", "student_id"}
MERGED_VALUES = {"验证码", "电话号码", "邮箱", "金融账号", "认证信息", "身份证号", "学号／工号",
                 "社交账号", "微信账号", "QQ 账号", "证件号"}
# Translate legacy proposal reasons into the same evidence groups used by 056.
CODE_REASONS = ("同列编号", "编号标签附近有数字", "编号标签后有疑似编号", "标签的邻近编号")
FIELD_REASONS = ("地址相关字段", "街路、楼栋或门牌结构", "地址标签相邻值或续行",
                 "出生日期字段", "出生标签相邻数字", "跨行日期日数", "补齐跨行日期范围",
                 "字段和值同一行", "角色称呼后可能有姓名")
AUTH_LABEL = re.compile(r"(?:验证码|口令|密码|\b(?:otp|passcode|password)\b)\s*[:：]?\s*\S", re.I)
NAME_LABEL = re.compile(r"姓名|名字|(?:full)?name")
HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]{2,4}")
LATIN_NAME = re.compile(r"[A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÖØ-öø-ÿ'’-]+"
                        r"(?: +[A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÖØ-öø-ÿ'’-]+){1,3}")
PUBLIC_LABELS = frozenset(map(norm, ("Order Status", "Packing Complete", "Payment Method",
                                    "Date of Issue", "Shipping Address", "Total Amount")))


def name_shape(text):
    text = unicodedata.normalize("NFKC", text).strip()
    word = norm(text)
    if word in HEADINGS or word in ROLES or word in COMMON or word in PUBLIC_LABELS or FIELD.fullmatch(word):
        return False
    return bool(HAN.fullmatch(word) and expanded.match(word) or LATIN_NAME.fullmatch(text))


def field_names(rows, people):
    """Use only nearest, unambiguous right values and eligible empty-column continuations."""
    anchors = [row for row in rows if NAME_LABEL.fullmatch(norm(row["text"]))]
    filled = set()
    associated = set()
    for anchor in anchors:
        first = min((row for row in rows if right(anchor, row)),
                    key=lambda row: row["bbox"][0], default=None)
        if first is None or not name_shape(first["text"]):
            continue
        if first["id"] not in people and not any(hit["category"] == "person_name" for hit in first.get("hits", [])):
            continue
        owners = [owner for owner in anchors if right(owner, first)]
        nearest = max(owner["bbox"][2] for owner in owners)
        if [owner for owner in owners if owner["bbox"][2] == nearest] == [anchor]:
            filled.add(anchor["id"])
            associated.add(first["id"])
    empty = [anchor for anchor in anchors if anchor["id"] not in filled]
    associated.update(row["id"] for row in rows if row["id"] in people
                      and name_shape(row["text"]) and any(below(anchor, row) for anchor in empty))
    return associated


def catalog_for(page, picks, *, people, structured):
    rows = page["regions"]
    by_id = {row["id"]: row for row in rows}
    direct = {row["id"] for row in page["display"]["detections"]}
    reasons = {row["id"]: row["matchReason"] for row in structured}
    field_ids = field_names(rows, people) | columns.columns(rows)
    field_ids.update(key for key, reason in mixed.matches(rows).items()
                     if any(tag in reason for tag in CODE_REASONS))
    added = [[] for _ in LEVELS]
    for pick in picks:
        key = pick["id"]
        kind = pick["detectionType"]
        row = by_id.get(key)
        if row is None:
            if kind in MERGED_VALUES:
                added[0].append(key)
            elif kind in {"个人关联日期", "姓名", "地址"}:
                added[1].append(key)
            else:
                added[3].append(key)
            continue
        hits = row.get("hits", []) if key in direct else ()
        if any("context_region_id" not in hit and (hit["category"] in DIRECT_VALUES or
               hit["category"] == "other_sensitive" and AUTH_LABEL.search(row["text"])) for hit in hits):
            added[0].append(key)
        elif (key in field_ids or kind == "个人关联日期"
              or any(hit["category"] != "person_name" or hit["reason"] != "姓名字符特征候选" for hit in hits)
              or any(tag in reasons.get(key, pick["matchReason"]) for tag in (*CODE_REASONS, *FIELD_REASONS))
              or (context.DATE.fullmatch(norm(row["text"])) and
                  (context.PRIVATE.intersection(context.neighbors(row, rows)[1])
                   or context.date_context(row, rows) in context.PRIVATE))):
            added[1].append(key)
        elif key in people:
            added[2].append(key)
        else:
            added[3].append(key)

    count = 0
    levels = []
    for (level_id, label), ids in zip(LEVELS, added, strict=True):
        count += len(ids)
        levels.append(dict(id=level_id, label=label, addedIds=ids, count=count))
    return dict(default=LEVELS[-1][0], levels=levels)
