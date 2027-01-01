"""Local surname-only review layer on top of 024. No roster or identity lookup."""

from pathlib import Path
import re, unicodedata

ROOT = Path(__file__).resolve().parent
from .candidate import review
from photoguard_b.forms import SURNAMES, OTHER
from photoguard_b.enhanced import STOP

# Hand-curated additions. The two characters of a compound surname are never split.
EXTRA = frozenset(
    "褚卫尤施孔严华金魏陶戚邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳"
    "酆鲍史唐费廉岑薛雷贺倪汤滕殷罗毕郝邬安常乐于时傅皮卞齐康伍余元卜顾孟平黄"
    "和穆萧尹姚邵湛汪祁毛禹狄米贝明臧计伏成戴谈茅庞纪舒屈项祝董梁杜阮蓝闵席季"
    "麻强贾路娄危江童颜郭梅盛林刁锺徐邱骆高夏蔡田樊胡凌霍虞万支柯昝管卢莫经房"
    "裘缪干解应宗丁宣贲邓郁单杭洪包诸左石崔吉钮龚程嵇邢滑裴陆荣翁荀羊於惠甄曲"
    "封芮羿储靳汲邴糜松井段富巫乌焦巴弓牧隗山谷车侯宓蓬全郗班仰秋仲伊宫宁仇栾"
    "甘厉戎祖武符刘景詹束龙叶幸司韶郜黎薄印宿白怀蒲邰从鄂索咸籍赖卓蔺屠蒙池乔"
    "阴郁胥能苍双闻莘党翟谭贡劳逄姬申扶堵冉宰郦雍桑桂濮牛寿通边扈燕冀郏浦尚农"
    "温别庄晏柴瞿阎连习容向古易廖庾步都耿满弘匡国文寇广禄阙东欧殳沃利蔚越夔隆"
    "师巩厍聂晁勾敖融冷訾辛阚那简饶空曾毋沙乜养鞠须丰巢关蒯相查后荆红游竺权逯"
    "盖益桓公帅缑亢况有琴商佟岳覃尉仝贠邸敬迟闵闫鄢區翟湯陳張劉趙黃楊吳鄭"
    "謝韓馮馬鄧羅蕭葉蘇鍾盧許孫賴賈鄒歐蘭嚴蕭"
)
COMPOUND = frozenset(
    "欧阳 司马 上官 诸葛 司徒 司空 夏侯 皇甫 尉迟 公孙 慕容 长孙 宇文 令狐 东方 西门 南宫 端木 独孤 轩辕 司寇 闻人 申屠 钟离 澹台 仲孙 拓跋 赫连 百里 濮阳 歐陽 司馬 諸葛".split()
)
ALL = SURNAMES | EXTRA
HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]{2,4}")
BLOCK = (
    STOP
    | OTHER
    | set(
        "申请 申请人 姓名 性别 电话 地址 中国 北京 上海 广东 江苏 王子 孙子 高中 高一 高二 高三 小学 马路 金额 金融 资金 文化 文字 文件 文档 文本 文号 工程 许可 管理 统一 联系 关系 专业 家长 学生 老师 学校 学院 签章 单位 日期 年月 日常 说明 方框 方式 方向 成绩 收件 公司 名称 曾用名 身份 付款 时间 周末 周一 周二 周三 周四 周五 周六 周日 常用 以上 以下 其他 序号 编号 身份证 负责人 人民币 办公室 通讯录 签名 联系人 个人信息 联系电话 联系方式 工作单位 录取通知".split()
    )
)
END = (
    "公司",
    "中心",
    "学院",
    "大学",
    "中学",
    "小学",
    "部门",
    "单位",
    "地址",
    "电话",
    "号码",
    "日期",
    "时间",
    "编号",
    "信息",
    "证明",
    "登记",
    "申请",
    "说明",
    "老师",
    "先生",
    "女士",
    "主任",
    "经理",
    "银行",
    "医院",
    "街道",
    "小区",
    "办公室",
    "委员会",
)


def clean(s):
    return "".join(unicodedata.normalize("NFKC", s).split()).strip("：:,，。;；·")


def match(text, mode="recall", anchor=False):
    s = clean(text)
    if not HAN.fullmatch(s):
        return False
    if mode == "basic":
        return s[0] in SURNAMES
    if mode not in ("wide", "filtered", "tier", "context", "core", "recall"):
        raise ValueError(mode)
    compound = s[:2] in COMPOUND
    if compound and len(s) == 2:
        return False
    if not compound and s[0] not in ALL:
        return False
    if mode == "wide":
        return True
    if s in BLOCK or s.endswith(END):
        return False
    if mode == "recall" and not compound:
        return anchor or len(s) == 3 or (len(s) == 2 and s[0] in SURNAMES)
    if mode in ("core", "context") and not compound:
        if mode == "context" and anchor:
            return True
        if s[0] not in SURNAMES or (mode == "context" and len(s) == 4):
            return False
    if mode == "tier" and not compound and s[0] not in SURNAMES and len(s) != 3:
        return False
    return True


def near_label(row, labels):
    x, y, r, b = row["bbox"]
    for l, t, u, v in labels:
        h = max(1, b - y, v - t)
        if abs(t + v - y - b) <= h and -0.35 * h <= x - u <= 5 * h:
            return True
        if -0.2 * h <= y - v <= 2 * h and abs(l + u - x - r) <= 3 * h:
            return True
    return False


def propose(page, mode="recall"):
    base = review(page)
    selected = {d["id"]: d for d in base["detections"]}
    w, h = (base["image"][key] for key in ("width", "height"))
    labels = [
        row["bbox"]
        for row in page["regions"]
        if clean(row["text"])
        in {
            "姓名",
            "姓氏",
            "联系人",
            "学生姓名",
            "收件人",
            "经办人",
            "负责人",
            "申请人",
            "监护人",
            "签名",
            "家长姓名",
            "姓名栏",
        }
    ]
    for row in page["regions"]:
        key = row["id"]
        if key in selected or not match(row["text"], mode, near_label(row, labels)):
            continue
        l, t, r, b = row["bbox"]
        pad = max(2, round(0.25 * (b - t)))
        selected[key] = dict(
            id=key,
            category="text",
            text=row["text"],
            bbox=[max(0, l - pad), max(0, t - pad), min(w, r + pad), min(h, b + pad)],
            detectionType="疑似姓名",
            matchReason="短中文文本以姓氏开头，请人工确认",
        )
    return dict(base, detections=list(selected.values()))
