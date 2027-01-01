"""Suppress weak label, surname and place-only candidates with independent safeguards."""

import re
from ..review035 import expanded, surname, positive, fields027 as geo
from .context import PRIVATE, DATE, NAME
from .proposals import norm, alias, band, valid

LABELS = {
    "银行卡号",
    "银行账号",
    "身份证号",
    "手机号码",
    "电话号码",
    "电子邮箱",
    "验证码",
    "学号",
    "工号",
    "姓名",
    "出生日期",
    "就诊日期",
    "乘车日期",
    "出生年月",
    "dateofbirth",
    "姓名拼音",
    "家庭地址",
    "通讯地址",
}


def intersects(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def matches(label, value):
    if label in PRIVATE or label == "出生年月":
        return bool(DATE.fullmatch(norm(value)))
    if label not in alias or norm(value) in LABELS:
        return False
    return valid(alias[label], value)


def has_value(label, row, rows, remaining):
    x, y, r, b = row["bbox"]
    h = b - y
    for other in rows:
        l, t, u, v = other["bbox"]
        if not (
            band(row["bbox"], other["bbox"])
            or (0 <= t - b <= h and abs(l - x) <= h / 2)
        ):
            continue
        if not matches(label, other["text"]):
            continue
        if any(a <= l and c <= t and d >= u and e >= v for a, c, d, e in remaining):
            return True
    return False


def filter_labels(rows, picks, boxes, extra):
    by_id = {row["id"]: row for row in rows}
    protected = {tuple(box) for _, _, box in extra}
    labels = {}
    for pick in picks:
        row = by_id.get(pick["id"])
        key = tuple(pick["bbox"])
        if (
            row
            and pick["detectionType"] == "疑似姓名"
            and norm(row["text"]) in LABELS
            and not any(
                other is not row and intersects(key, other["bbox"]) for other in rows
            )
        ):
            labels[key] = row
        else:
            protected.add(key)
    remaining = [
        box for box in boxes if tuple(box) not in labels or tuple(box) in protected
    ]
    drop = {
        key
        for key, row in labels.items()
        if key not in protected and has_value(norm(row["text"]), row, rows, remaining)
    }
    return [box for box in boxes if tuple(box) not in drop]


# Exact whole terms, not a ban on a surname or any single character.
COMMON = frozenset(
    """
公司 企业 集团 学校 医院 银行 商店 商品 价格 金额 余额 数量 合计 单价 单位
订单 订单号 运费 付款 支付 收款 转账 发票 收据 现金 折扣 退款 交易 账户
时间 日期 星期 今天 昨天 明天 上午 下午 周末 年月 电话 地址 联系方式
姓名 性别 年龄 国籍 民族 编号 序号 名称 类型 状态 备注 说明 信息 个人信息
首页 返回 确认 取消 确定 查询 搜索 登录 注册 设置 编辑 复制 分享 收藏 删除
保存 下载 打印 详情 查看 更多 全部 其他 管理 服务 帮助 通知 文件 文档
工作单位 申请日期 申请人 联系人 收件人 收货人 经办人 负责人 签名 签字
""".split()
)
FIELD = re.compile(
    r"[一-鿿]{1,2}(?:编号|号码|日期|时间|金额|数量|名称|类型|状态|信息|方式|单位|合计|说明|记录|明细)"
)
ANCHORS = frozenset(
    "姓名 姓氏 姓名栏 本人姓名 真实姓名 联系人 学生姓名 收件人 收货人 经办人 负责人 申请人 监护人 签名 签字 家长姓名 患者 患者姓名 持卡人 乘客 乘车人".split()
)
REASONS = ("短中文文本以姓氏开头", "短中文以姓氏开头")


def weak(pick):
    return (
        pick["detectionType"] == "疑似姓名"
        and pick["matchReason"].startswith(REASONS)
        and expanded.match(pick["text"])
    )


def retain(row, anchors, people, policy):
    text = surname.clean(row["text"])
    if (
        row["id"] in people
        or surname.near_label(row, anchors)
        or any(hit["category"] == "person_name" for hit in row.get("hits", []))
        or text[:2] in expanded.NAMES
        and len(text) > 2
    ):
        return True
    if policy == "strict":
        return surname.match(text)
    if policy != "guard":
        raise ValueError(policy)
    if text in COMMON or FIELD.fullmatch(text):
        return False
    # Preserve ambiguous 2-3 character names. Require a second negative signal for four.
    if len(text) == 4 and not surname.match(text):
        return positive(text)
    return True


def reduce_short(rows, picks, boxes, extra, people, policy="guard"):
    by_id = {row["id"]: row for row in rows}
    anchors = [row["bbox"] for row in rows if surname.clean(row["text"]) in ANCHORS]
    protected = {tuple(box) for _, _, box in extra}
    drop = set()
    for pick in picks:
        key = tuple(pick["bbox"])
        row = by_id.get(pick["id"])
        if not row or not weak(pick) or retain(row, anchors, people, policy):
            protected.add(key)
            continue
        if any(other is not row and intersects(key, other["bbox"]) for other in rows):
            protected.add(key)
            continue
        drop.add(key)
    return [box for box in boxes if tuple(box) not in drop - protected]


# D045 population tier including spelling variants. See B/pretrained/README.md.
COMMON_INITIALS = frozenset("丁万严于任何余侯傅冯刘劉卢史叶吕吳吴呂周唐嚴夏姚姜孔孙孟孫宋尹崔廖张張彭徐戴方曹曾朱李杜杨林梁楊武段毛江汪沈洪潘熊王田白盧石秦程罗羅肖胡苏范莫萧萬葉董蒋蔡蔣蕭薛蘇袁覃許謝譚许谢谭賀賈賴贺贾赖赵趙邓邱邵邹郑郝郭鄒鄧鄭金錢鍾钟钱閻闫阎陆陈陳陶陸雷韋韓韦韩顧顾馬馮马高魏黃黄黎龍龔龙龚")


def reduce_ranked(rows, picks, boxes, extra, people):
    """Filter weak out-of-tier suggestions left after the D044 padding guard."""
    by_id = {r["id"]: r for r in rows}
    anchors = [r["bbox"] for r in rows if surname.clean(r["text"]) in ANCHORS]
    protected = {tuple(box) for _, _, box in extra}
    drop = set()
    for pick in picks:
        key = tuple(pick["bbox"])
        row = by_id.get(pick["id"])
        if not row or not weak(pick):
            protected.add(key)
            continue
        text = surname.clean(row["text"])
        if (row["id"] in people or row.get("hits") or surname.near_label(row, anchors)
                or (len(text) > 2 and text[:2] in expanded.NAMES)
                or text[0] in COMMON_INITIALS or (len(text) < 4 and positive(text))
                or any(r is not row and intersects(row["bbox"], r["bbox"]) for r in rows)):
            protected.add(key)
        else:
            drop.add(key)
    return [b for b in boxes if tuple(b) not in drop - protected]


def restore_name_bounds(rows, picks, boxes):
    """Restore the original margin only for explicit inline names trimmed by 040."""
    by_id = {row["id"]: row for row in rows}
    result = boxes.copy()
    for pick in picks:
        row = by_id.get(pick["id"])
        if not row or pick["detectionType"] != "姓名" or not NAME.match(row["text"]):
            continue
        x, y, r, b = pick["bbox"]
        if any(l <= x and t <= y and u >= r and v >= b for l, t, u, v in result):
            continue
        result = [
            box
            for box in result
            if not (x <= box[0] and y <= box[1] and r >= box[2] and b >= box[3])
        ]
        result.append(pick["bbox"])
    return result


STRUCTURE = re.compile(
    r"省|自治区|自治州|[市县区镇乡村路街巷弄幢楼室栋座号里苑]|社区|公寓|小区|大厦|花园|广场|单元|大道|胡同"
)
PUBLIC = re.compile(
    r"有限公司|集团|银行|大学|学院|学校|医院|新闻|公告|通知|日报|天气|欢迎|旅游|博物馆|出版社"
)
OTP_LABELS = frozenset(label for label, kind in alias.items() if kind == "otp")


def weak_location(text):
    s = geo.clean(text).strip(":，,。")
    if s in geo.AREAS or geo.LABEL.search(s) or geo.address_reason(s, False):
        return False
    # Do not reject adjacent place names or a short fragment of a personal address.
    matches = [
        (i, i + n)
        for n in geo.LENS
        for i in range(len(s) - n + 1)
        if s[i : i + n] in geo.AREAS
    ]
    if not matches or min(end for _, end in matches) <= max(
        start for start, _ in matches
    ):
        return False
    start, end = max(matches, key=lambda span: span[1] - span[0])
    if STRUCTURE.search(s[:start] + s[end:]) or re.search(r"\d", s[end : end + 8]):
        return False
    # A place in running prose is weak evidence. Preserve compact fields.
    sentence = len(s) >= 12 and (start >= 4 or re.search(r"[，。；！？、,;!?]", s))
    return bool(PUBLIC.search(s) or sentence)


def trim_places(page, boxes, picks, extra, people):
    rows = page["regions"]
    by_id = {r["id"]: r for r in rows}
    anchors = [r for r in rows if geo.LABEL.search(geo.clean(r["text"]))]
    protected = {tuple(box) for _, _, box in extra}
    drop = set()
    for pick in picks:
        box = tuple(pick["bbox"])
        row = by_id.get(pick["id"])
        if (
            row
            and pick["detectionType"] == "疑似地址"
            and "省市区地名" in pick["matchReason"]
            and row["id"] not in people
            and not row.get("hits")
            and weak_location(row["text"])
            and not any(
                geo.neighbor(a, row) or geo.neighbor(a, row, True) for a in anchors
            )
            and not any(r is not row and intersects(box, r["bbox"]) for r in rows)
        ):
            drop.add(box)
        else:
            protected.add(box)
    return [box for box in boxes if tuple(box) not in drop - protected]


def otp_values(rows):
    for label in rows:
        text = norm(label["text"])
        if text not in OTP_LABELS:
            if any(
                text.startswith(k) and valid("otp", text[len(k) :].lstrip(":"))
                for k in OTP_LABELS
            ):
                yield label["bbox"]
            continue
        x, y, r, b = label["bbox"]
        height = b - y
        below = []
        for row in rows:
            l, t, u, v = row["bbox"]
            if (
                0 <= t - b <= 2 * height
                and abs(l - x) <= height
                and max(l, x) < min(u, r)
                and 0.45 * height <= v - t <= 2 * height
            ):
                below.append(row)
        if not below:
            continue
        first = min(below, key=lambda d: (d["bbox"][1], d["bbox"][0]))
        start = first["bbox"]
        line = [first] + sorted(
            [d for d in rows if d is not first and band(start, d["bbox"])],
            key=lambda d: d["bbox"][0],
        )
        digits = ""
        best = None
        left, top, right, bottom = start
        for part in line:
            l, t, u, v = part["bbox"]
            value = norm(part["text"])
            if (
                l - right > height
                or not re.fullmatch("[0-9]+", value)
                or len(digits + value) > 8
            ):
                break
            digits += value
            top, right, bottom = min(top, t), u, max(bottom, v)
            if valid("otp", digits):
                best = [left, top, right, bottom]
        if best:
            yield best


def supplement(boxes, codes, shape):
    h, w = shape[:2]
    result = boxes.copy()
    for x, y, r, b in codes:
        if not any(l <= x and t <= y and u >= r and v >= b for l, t, u, v in result):
            result.append([max(0, x - 3), max(0, y - 3), min(w, r + 3), min(h, b + 3)])
    return result
