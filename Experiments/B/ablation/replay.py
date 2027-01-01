"""Recompute all 60 rows from anonymous coverage histograms."""
import csv
from collections import Counter, defaultdict
from pathlib import Path
from itertools import combinations

ROOT = Path(__file__).resolve().parent


def read(filename):
    with (ROOT / filename).open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def replay():
    expected = {(r["dataset"], r["pad"], r["group"]): r for r in read("results.csv")}
    batches = defaultdict(list)
    for row in read("counts.csv"):
        bins = [int(row[str(i)]) for i in range(16)]
        assert min(bins) >= 0 and sum(bins) > 0
        batches[row["dataset"], row["pad"]].append((row["role"], bins))
    assert len(batches) == 4 and len(expected) == 60
    for (dataset, pad), records in batches.items():
        assert sum(role == "ids" for role, _ in records) == 1
        for size in range(1, 5):
            for subset in combinations("FBLS", size):
                mask = sum(1 << "FBLS".index(c) for c in subset)
                stats = Counter()
                for role, bins in records:
                    n = sum(bins)
                    hit = sum(count for code, count in enumerate(bins) if code & mask)
                    if role == "ids":
                        stats["candidates"] += hit
                    elif role == "keep":
                        stats.update(ordinary=1, touch=int(hit > 0), pixels=hit, area=n)
                    else:
                        assert role in ("hide", "name")
                        stats.update(sensitive=1, full=int(hit == n), miss=int(hit == 0))
                        if role == "name":
                            stats.update(names=1, name_full=int(hit == n))
                key = dataset, pad, "".join(subset)
                ref = expected.pop(key)
                stats["complete_pct"] = round(100 * stats["full"] / stats["sensitive"], 3)
                stats["area_pct"] = round(100 * stats["pixels"] / stats["area"], 3)
                for field, value in stats.items():
                    if float(ref[field]) != value:
                        raise ValueError((key, field, value, ref[field]))
        print(dataset, pad, "15/15 matched")
    assert not expected


if __name__ == "__main__":
    replay()
