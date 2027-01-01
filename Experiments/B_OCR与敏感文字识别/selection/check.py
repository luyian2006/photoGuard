"""Compare the five field classifiers with the report and compute micro scores."""
from pathlib import Path
import json
import csv
from collections import Counter

ROOT = Path(__file__).resolve().parent


def read(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def main():
    for row in read("server.csv"):
        ratio = int(row["联合正确"]) / int(row["区域数"])
        assert f"{ratio:.2%}" == row["联合OCR"]
    schemes = dict(zip(["默认规则 v2", "实验规则 dev3", "dev3 + CNN", "dev3 + BERT", "dev3 + 双模型"],
                       ["v2", "dev3", "cnn_guard", "bert_guard", "union"]))
    labels = dict(zip(["姓名", "手机", "地址", "邮箱", "证件号"],
                      ["person_name", "phone", "address", "email", "id_number"]))
    vote = json.loads((ROOT / "vote.json").read_text(encoding="utf8"))
    seen = set()
    for row in read("categories.csv"):
        key = schemes[row["方案"]], labels[row["类别"]]
        ref = vote[key[0]][key[1]]
        assert all(int(row[k.upper()]) == ref[k] for k in ("tp", "fp", "fn")), key
        assert int(row["真值"]) == ref["tp"] + ref["fn"]
        assert row["召回率"] == f'{ref["tp"] / int(row["真值"]):.2%}'
        seen.add(key)
    assert len(seen) == 25
    for source in ("../history/zh_bert_001.json", "43.json", "44.json", "vote.json"):
        raw = json.loads((ROOT / source).read_text(encoding="utf8"))
        for key in schemes.values():
            total = Counter()
            for counts in raw[key].values():
                total.update(counts)
            tp, fp, fn = (total[k] for k in ("tp", "fp", "fn"))
            assert tp + fn == 59
            print(source, key, tp, fp, fn, f"{tp/(tp+fp):.2%}", f"{tp/59:.2%}", f"{2*tp/(2*tp+fp+fn):.2%}")


if __name__ == "__main__":
    main()
