"""只读实验 056 的聚合数据，在标准输出生成 Markdown 表格。"""
import json
from pathlib import Path

root = Path(__file__).resolve().parent / "056"
levels = ["explicit", "field", "ner", "recall"]
names = dict(person_name="姓名", phone="电话", email="邮箱", address="地址",
             student_id="学号", id_number="证件号", bank_account="银行账户",
             other_sensitive="其他敏感", personal_date="个人日期", birth_date="出生日期")
for batch, title in [("63", "混合图 63 张"), ("038", "MultiPriv 确认图 177 张")]:
    data = json.loads((root / f"history{batch}_summary.json").read_text(encoding="utf-8"))
    print(f"## {title}\n")
    print("|档位|候选数|完整 / 敏感|完整率|部分|全漏|受遮 / 普通|普通受遮率|普通受遮面积比|")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for i,k in enumerate(levels,1):
        t = data["totals"][k]
        cats = data["categories"][k]
        for field in ["full","partial","zero","n"]:
            assert sum(c.get(field,0) for c in cats.values()) == t.get("sensitive" if field=="n" else field,0)
        for c in cats.values():
            assert c["n"] == sum(c.get(f,0) for f in ["full","partial","zero"])
        print(f"|{i}|{t['candidates']}|{t['full']}/{t['sensitive']}|{t['full']/t['sensitive']:.2%}|{t.get('partial',0)}|{t.get('zero',0)}|{t['touched']}/{t['ordinary']}|{t['touched']/t['ordinary']:.2%}|{t['masked_pixels']/t['ordinary_pixels']:.2%}|")
    print("\n|类别|标注数|1 档完整|2 档完整|3 档完整|4 档完整|4 档部分|4 档全漏|")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for label,c in cats.items():
        values = [data["categories"][k][label].get("full",0) for k in levels]
        assert values == sorted(values)
        print("|"+"|".join(map(str,[names[label],c["n"],*values,c.get("partial",0),c.get("zero",0)]))+"|")
    print()
