"""Optional v1 classifier. No model imports or file access at import time."""
from collections import Counter
from copy import deepcopy
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median
import unicodedata

VERSION = "candidate-linear-009"
NAME_HEADERS = {"姓名", "学生姓名", "联系人姓名", "收件人姓名"}
ADDRESS_HEADERS = {"地址", "住址", "通讯地址", "联系地址", "家庭住址", "居住地址"}
HEADERS = NAME_HEADERS | ADDRESS_HEADERS | {
    "岗位", "部门", "单位", "类别", "性别", "电话", "手机号", "联系电话", "联系方式",
    "学号", "班级", "年龄", "序号", "学校", "职务", "专业",
}
STOP = HEADERS | {"合计", "总计", "小计", "备注", "签字", "日期", "说明"}
THRESHOLD = math.log(0.8 / 0.2)


def normalize(text):
    return "".join(unicodedata.normalize("NFKC", text).split()).lower()


def is_name_value(text):
    return (text not in STOP and text not in {"未知", "不详", "暂无", "空白"}
            and re.fullmatch("[一-鿿]{2,4}", text) is not None)


def aligned_boxes(regions):
    """Estimate a common baseline only for layout. Never rewrite OCR coordinates."""
    boxes = [r["bbox"] for r in regions]
    if len(boxes) < 4:
        return boxes
    angles = []
    for row in regions:
        a, b, c, d = row["corners"]
        angles.append(math.atan2(b[1]-a[1]+c[1]-d[1], b[0]-a[0]+c[0]-d[0]))
    angle = median(angles)
    if not 1.5 <= abs(math.degrees(angle)) <= 18:
        return boxes
    if sum(abs(v-angle) < .06 for v in angles) < .55 * len(angles):
        return boxes
    cos, sin = math.cos(angle), math.sin(angle)
    result = []
    for row in regions:
        xs, ys = zip(*[(x*cos+y*sin, y*cos-x*sin) for x, y in row["corners"]])
        result.append([min(xs), min(ys), max(xs), max(ys)])
    return result


def layout_candidates(texts, boxes):
    names, addresses = set(), set()
    order = sorted(range(len(boxes)), key=lambda i: boxes[i][1])
    for i, text in enumerate(texts):
        if text not in NAME_HEADERS | ADDRESS_HEADERS:
            continue
        x, y, right, bottom = boxes[i]
        h = max(1, bottom-y)
        if text in NAME_HEADERS:
            peers = [j for j in order if j != i and abs(boxes[j][1]-y) < .55*h]
            if not peers or any(texts[j] not in HEADERS for j in peers):
                continue
            column = []
            for j in order:
                left, top, _, _ = boxes[j]
                if not bottom-.25*h <= top <= bottom+22*h or abs(left-x) > h:
                    continue
                if texts[j] in STOP:
                    break
                if not is_name_value(texts[j]):
                    continue
                if any(abs(l-boxes[k][0]) < h and abs(t-top) < .55*h
                       for k in peers for l, t, _, _ in boxes if abs(l-left) > h):
                    column.append(j)
            if len(column) >= 3:
                names.update(column)
        else:
            first = min((j for j in order if right-.15*h <= boxes[j][0] < right+9*h
                         and abs(boxes[j][1]-y) < .55*h), key=lambda j: boxes[j][0], default=None)
            if first is None:
                continue
            left, top, _, _ = boxes[first]
            second = next((j for j in order if abs(boxes[j][0]-left) < h
                           and top+.65*h < boxes[j][1] < top+2.45*h), None)
            if second is None or any(abs(t-boxes[second][1]) < .45*h and abs(l-x) < h
                                     for l, t, _, _ in boxes):
                continue
            if (re.search("[省市区县镇村]", texts[first])
                    and re.search("[路街巷道村弄]", texts[first]+texts[second])
                    and re.search("[号栋楼室单元0-9]", texts[second])):
                addresses.update((first, second))
    return names, addresses


class EnhancedClassifier:
    """Add evidence to stable hits, retaining every v1 region and its geometry."""

    def __init__(self, path):
        self.path = Path(path)
        self.model = None

    def _load(self):
        if self.model is None:
            try:
                if self.path.suffix == ".gz":
                    with gzip.open(self.path, "rt", encoding="utf8") as stream:
                        model = json.load(stream)
                else:
                    model = json.loads(self.path.read_text(encoding="utf8"))
                if model.get("feature_encoding") not in (None, "sha256"):
                    raise ValueError("Unsupported feature encoding")
                if model["version"] != 1:
                    raise ValueError("Unsupported model")
                for key in ("name", "address"):
                    part = model[key]
                    if not part["weights"] or not math.isfinite(part["bias"]):
                        raise ValueError("Invalid coefficients")
                    if not all(map(math.isfinite, part["weights"].values())):
                        raise ValueError("Invalid coefficients")
                address = model["address"]
                if (address["weights"].keys() != address["idf"].keys()
                        or not all(math.isfinite(x) and x > 0 for x in address["idf"].values())):
                    raise ValueError("Invalid IDF")
            except (EOFError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                raise FileNotFoundError("Enhanced model unavailable") from exc
            self.model = model
        return self.model

    def __call__(self, regions):
        model = self._load()
        name, addr = model["name"], model["address"]
        def feature_id(token):
            if model.get("feature_encoding") == "sha256":
                return hashlib.sha256(token.encode("utf8")).hexdigest()
            return token

        output = deepcopy(regions)
        texts = [normalize(r["text"]) for r in output]
        names, addresses = layout_candidates([s.strip(":") for s in texts], aligned_boxes(output))
        for i, (s, row) in enumerate(zip(texts, output)):
            hits = row["hits"]
            def add(category, reason):
                if not any(h["category"] == category for h in hits):
                    hits.append(dict(category=category, reason=reason,
                                     span=[0, len(unicodedata.normalize("NFKC", row["text"]))]))
            if is_name_value(s):
                features = {"first="+s[0], "length="+str(len(s))} | {"rest="+c for c in s[1:]}
                if i in names:
                    add("person_name", "姓名表头及多行对齐")
                elif name["bias"] + sum(name["weights"].get(feature_id(k), 0) for k in features) >= THRESHOLD:
                    add("person_name", "姓名字符特征候选")
            if i in addresses:
                add("address", "地址标签及相邻行")
            elif len(s) >= 5:
                counts = Counter(s[j:j+n] for n in (1, 2, 3) for j in range(len(s)-n+1))
                vec = {}
                for token, count in counts.items():
                    k = feature_id(token)
                    if k in addr["idf"]:
                        vec[k] = count * addr["idf"][k]
                norm = math.sqrt(sum(x*x for x in vec.values()))
                if norm and addr["bias"] + sum(addr["weights"][k]*v for k,v in vec.items())/norm >= THRESHOLD:
                    add("address", "地址字符特征候选")
            row.update(rule_version=VERSION, sensitive_type=hits[0]["category"] if hits else None)
        return output
