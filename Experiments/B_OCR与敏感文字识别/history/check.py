"""Check paired controls against their own annotation version."""
from pathlib import Path
import json
import csv

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf8"))


def main():
    ner = read("035_results")["stats"]
    for group in "ABCDE":
        t = ner[group]
        assert t["full"] + t["partial"] + t["zero"] == t["n"] == 257
        assert t["keep"] == 420
        print(group, t["full"], ner[group + "/person_name"]["full"], t["hit"])
    scores = read("049_results")["history"]["scores"]
    assert scores["D045"]["full"] == scores["D049"]["full"] == 107
    assert scores["D045"]["touched"] - scores["D049"]["touched"] == 73
    for run in ("050", "051", "053", "054"):
        for batch, n, ordinary in (("history63",112,866), ("history038",327,1691), ("dev28",174,386)):
            data = read(run + "_" + batch)
            for group, t in data.items():
                assert (t["sensitive"], t["ordinary"]) == (n, ordinary)
                assert t.get("full",0) + t.get("zero",0) <= n
                assert t.get("touched",0) <= ordinary
            print(run, batch, [(k, v.get("full",0), v.get("touched",0)) for k,v in data.items()])
    runs = read("052_results")["equal_size_runs"]
    assert len(runs) == 5
    for arm in ("legacy","corpus"):
        assert all(x[arm]["false_positive"] == 3 for x in runs.values())
    with (ROOT / "055_rotation.csv").open(encoding="utf8") as f:
        row = next(csv.DictReader(f))
        assert int(row["marks"]) == int(row["full"]) == 12
        print("Area reduction", f'{1-int(row["polygon_pixels"])/int(row["rectangle_pixels"]):.1%}')


if __name__ == "__main__":
    main()
