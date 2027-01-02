"""复算报告表 8–10，交叉检查表 7 文字接口记录。仅需 Python 标准库。"""
import csv
import json
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import mean, median

DATA = Path(__file__).resolve().parent / "data"


def read(name, key, count):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len({r[key] for r in rows}) == count, name
    return rows


def summary(label, rows, before, after):
    a = [float(r[before]) for r in rows]
    b = [float(r[after]) for r in rows]
    assert all(x > y > 0 for x, y in zip(a, b)), label
    x, y = mean(a), mean(b)
    values = (f"{x:.2f}", f"{y:.2f}", f"{x-y:.2f}", f"{1-y/x:.1%}",
              f"{median(a):.2f}", f"{median(b):.2f}")
    print(label, len(rows), *values)
    return values


def check_pairs(web, ocr):
    rows = [json.loads(line) for line in
            (DATA / "pairs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 110
    api = {row["id"]: row for row in rows if "serial" in row}
    text = {row["id"]: row for row in rows if "off" in row}
    assert len(api) == 40 and len(text) == 70
    for row in web:
        record = api[row["样图"]]
        a, b = record["serial"], record["parallel"]
        assert ("串行", "并行")[record["first"]] == row["先运行"]
        assert a["digest"] == b["digest"] and len(a["digest"]) == 64
        assert a["count"] == b["count"] == int(row["候选数量"])
        assert (a["t"], b["t"]) == (float(row["串行秒"]), float(row["并行秒"]))
    for row in ocr:
        record = text[row["编号"]]
        assert ("关闭", "开启")[record["first"]] == row["先运行"]
        assert record["off"]["clean"] == record["on"]["clean"]
        for mode, key in [("关闭", "off"), ("开启", "on")]:
            result = record[key]
            assert result["calls"] > 0 and len(result["clean"]) == 64
            assert result["t"] == float(row[mode+"秒"])
            assert result["rec"] == float(row["识别器"+mode+"加速秒"])
            assert result["n"] == int(row["文字区域数"])
            assert result["selected"] == int(row["隐私候选数"])


def main():
    if not __debug__:
        raise RuntimeError("请勿使用 -O 或 -OO 关闭断言")
    web = read("网页40张.csv", "样图", 40)
    ocr = read("文字70张.csv", "编号", 70)
    check_pairs(web, ocr)
    assert all(r["除临时标识外响应一致"] == "True" for r in web)
    assert all(r["除置信度外一致"] == "True" for r in ocr)
    print("分组 图片数 优化前均值 优化后均值 平均节省 降幅 前中位数 后中位数（秒）")
    for name in ("短文本", "混合场景", "局部遮挡", "二维码大图"):
        rows = [r for r in web if r["场景"] == name]
        assert Counter(r["先运行"] for r in rows) == {"串行": 5, "并行": 5}
        summary(name, rows, "串行秒", "并行秒")
    assert summary("表8", web, "串行秒", "并行秒") == (
        "9.36", "4.01", "5.35", "57.2%", "9.13", "3.67")
    for order, change in [("串行", "56.9%"), ("并行", "57.4%")]:
        rows = [r for r in web if r["先运行"] == order]
        assert summary("先"+order, rows, "串行秒", "并行秒")[3] == change

    assert Counter(r["先运行"] for r in ocr) == {"开启": 35, "关闭": 35}
    for low, high, size, change in [(0, 20, 27, "54.7%"), (20, 70, 26, "64.0%"),
                                    (70, float("inf"), 17, "69.5%")]:
        rows = [r for r in ocr if low <= int(r["文字区域数"]) < high]
        assert len(rows) == size
        assert summary(f"[{low},{high})", rows, "关闭秒", "开启秒")[3] == change
    scenes = Counter(r["场景"] for r in ocr)
    assert scenes["中文表单"] == 16 and sorted(scenes.values()) == [6]*9+[16]
    for name in scenes:
        summary(name, [r for r in ocr if r["场景"] == name], "关闭秒", "开启秒")
    assert summary("表9、10", ocr, "关闭秒", "开启秒") == (
        "18.35", "6.14", "12.21", "66.6%", "11.22", "4.14")
    for mode, p95, rec, other in [("关闭", 54.24, 1096.10, 188.14),
                                  ("开启", 17.55, 235.31, 194.22)]:
        times = sorted(float(r[mode+"秒"]) for r in ocr)
        total = sum(float(r["识别器"+mode+"加速秒"]) for r in ocr)
        assert round(times[ceil(.95*len(times))-1], 2) == p95
        assert (round(total, 2), round(sum(times)-total, 2)) == (rec, other)
    assert sum(int(r["文字区域数"]) for r in ocr) == 3249
    assert sum(int(r["隐私候选数"]) for r in ocr) == 643

    candidates = {r["编号"]: int(r["隐私候选数"]) for r in ocr}
    lines = (DATA / "text_api.log").read_text(encoding="utf-8-sig").splitlines()
    assert len(lines) == 14 and lines[-1] == "ok"
    ids = []
    for line in lines[1:-1]:
        key, seconds, backend, status, actual, expected = line.split()
        assert backend == "mkldnn" and status == "ready" and float(seconds) > 0
        assert int(actual) == int(expected) == candidates[key]
        ids.append(key)
    assert len(set(ids[:10])) == 10 and ids[10:] == [ids[0], ids[4]]
    print("通过：接口记录 12 次，网页 40 对，文字 70 对。")


if __name__ == "__main__":
    main()
