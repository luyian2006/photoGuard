"""Check arithmetic in the archived aggregate evaluation records (no inference)."""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "archive" / "docs"

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def close(actual, expected, name):
    if not math.isclose(float(actual), expected, rel_tol=1e-8, abs_tol=1e-9):
        raise ValueError(f"{name}: {actual} != {expected}")

def counts(row, label, images=None):
    tp, fp, fn, gt = (int(row[k]) for k in ("tp", "fp", "fn", "gt"))
    if min(tp, fp, fn, gt) < 0 or tp + fn != gt:
        raise ValueError(f"{label}: inconsistent TP/FN/GT")
    for k, n, d in (("precision", tp, tp + fp), ("recall", tp, gt),
                     ("f1", 2 * tp, 2 * tp + fp + fn)):
        if row.get(k) not in (None, ""):
            close(row[k], n / d if d else 0, f"{label}.{k}")
    if images:
        for k in ("fp_per_image", "fp_mean_per_image"):
            if row.get(k) not in (None, ""):
                close(row[k], fp / images, f"{label}.{k}")

def main():
    face = read_json(DOCS / "evidence" / "face_final_metrics.json")
    for name, row in face["results"].items():
        counts(row, name, face["images"])
    qr = read_json(DOCS / "evidence" / "qr_final_metrics.json")
    for row in qr["threshold_metrics"]:
        counts(row, f'{row["model"]}@{row["threshold"]}', row["images"])
    feedback = read_json(DOCS / "C_FEEDBACK_RESULTS_20261225.json")["comparison"]
    for phase in ("before", "after", "final_all_labeled"):
        for kind, row in feedback[phase].items():
            counts(row, f"feedback/{phase}/{kind}")
    challenge = read_json(DOCS / "CHALLENGE_RESULTS_20261228.json")
    for kind, group in challenge["groups"].items():
        for phase in ("before", "after"):
            counts(group[phase], f"challenge/{kind}/{phase}")
    for group, item in challenge["legacy_gate_and_geometry"]["groups"].items():
        for phase in ("before", "after", "geometry"):
            if phase in item:
                counts(item[phase], f"gate/{group}/{phase}")
    with (ROOT / "metrics_summary.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        if all(row.get(k) not in (None, "") for k in ("tp", "fp", "fn", "gt")):
            counts(row, f'CSV {row["model"]}@{row["threshold"]}', int(row["images"]))
        elif row.get("precision") and row.get("recall") and row.get("f1"):
            p, r = float(row["precision"]), float(row["recall"])
            close(row["f1"], 2*p*r/(p+r) if p+r else 0, "CSV P/R-derived F1")
    print(f"PASS: {len(face['results'])} face configurations, {len(qr['threshold_metrics'])} QR working points, feedback/challenge counts, {len(rows)} summary rows. No new inference performed.")
    import runpy
    runpy.run_path(str(ROOT / "verify_local.py"), run_name="__main__")

if __name__ == "__main__":
    main()
