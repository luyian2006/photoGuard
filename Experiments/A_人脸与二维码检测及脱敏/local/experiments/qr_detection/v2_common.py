"""Frozen inputs and helpers shared by round-two QR scripts."""

import json
from pathlib import Path

from prepare import DATASETS, HERE, PREPARED, SMALL_EDGE, digest, require


NAME = "zvz_v8n_hardneg_v2"
ROOT = HERE / "v2"
V2_DATA = ROOT / "data" / NAME
PLAN = HERE / "v2_config.json"
FIRST_WEIGHTS = HERE / "runs/zvz_v8n_01/weights/best.pt"
FIRST_COMPARISON = HERE / "comparisons/zvz_v8n_vs_opencv_01"
REPAIRED_METRICS = HERE / "analysis/opencv_repair_20261214/full_02/metrics.json"
FROZEN_INDEX_SHA = "9ede7c2fcf1e788a45efb66a3f1e412285bd160de47cc62f77b00c91ff1f0097"
FIRST_WEIGHTS_SHA = "5d61d94e583daa10f62a4e00983fdf84ff7e79647e5330ba778feabf309cfc27"
FIRST_CACHE_SHA = "c67014e70b5aedbc63e7c2c4fb09dec89b9c9189c2f0baeb04418f6861211b13"
FIRST_METRICS_SHA = "e1e881855e8bca3defc669bd1b1fac47929ca8db2579a7a81bf86c1618d718fb"
REPAIRED_METRICS_SHA = "4945b2a0fd01978e576873869b49798312b6629d7f320b250b578cbe41a48b24"


def read_json(path):
    return Path(path).read_text(encoding="utf-8-sig")


def load_json(path):
    return json.loads(read_json(path))


def frozen_index():
    f = PREPARED / "index.json"
    require(digest(f) == FROZEN_INDEX_SHA, "Frozen dataset index changed")
    index = load_json(f)
    for split in ("train", "val"):
        require(digest(DATASETS / "processed" / f"qr_{split}.jsonl") == index["manifests"][split],
                f"Frozen {split} membership changed")
    return index


def first_weights():
    require(digest(FIRST_WEIGHTS) == FIRST_WEIGHTS_SHA, "First-round weights do not match the frozen digest")
    return FIRST_WEIGHTS


def is_small(row):
    return any(t["shortest_edge_px"] < SMALL_EDGE for t in row["targets"])


def original_records(split):
    lines = (DATASETS / "processed" / f"qr_{split}.jsonl").read_text(encoding="utf8").splitlines()
    return {r["id"]: r for r in map(json.loads, lines)}


def new_under_root(path):
    path = Path(path).resolve()
    require(path != ROOT and path.is_relative_to(ROOT), "Output must be a new directory under qr_detection/v2.")
    path.mkdir(parents=True, exist_ok=False)
    return path
