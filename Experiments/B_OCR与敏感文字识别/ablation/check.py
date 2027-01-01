"""Check the supplied ablation CSVs; Python 3.10+, standard library only."""
import csv
import itertools
from pathlib import Path


def rows(name):
    with Path(__file__).with_name(name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def validate():
    source = rows("results.csv")
    assert len(source) == 60
    groups = {''.join(g) for n in range(1, 5) for g in itertools.combinations("FBLS", n)}
    for batch, n, ordinary in (("history63", 112, 866), ("history038", 327, 1691)):
        for pad in ("0", "0.35"):
            data = {r["group"]: r for r in source if r["dataset"] == batch and r["pad"] == pad}
            assert set(data) == groups
            for g, r in data.items():
                assert (int(r["sensitive"]), int(r["ordinary"])) == (n, ordinary)
                assert abs(100 * int(r["full"]) / n - float(r["complete_pct"])) < 0.00051
                assert abs(100 * int(r["pixels"]) / int(r["area"]) - float(r["area_pct"])) < 0.00051
                for h in groups:
                    if set(h) < set(g):
                        for key in ("full", "touch", "pixels", "candidates"):
                            assert int(data[h][key]) <= int(r[key]), (batch, pad, g, h, key)
            best = min(data, key=lambda g: (-int(data[g]["full"]), int(data[g]["pixels"])))
            print(batch, pad, best, data[best]["full"], data[best]["area_pct"])
    pair = rows("ablation_021.csv")
    assert len(pair) == 4
    for r in pair:
        assert sum(int(r[key]) for key in ("full", "zero", "partial")) == int(r["targets"]) == 120
        assert abs(100 * int(r["damage"]) / int(r["keep"]) - float(r["area_pct"])) < 0.000001
    print("PASS: 60 combinations and 4 layout / padding controls")


if __name__ == "__main__":
    validate()

