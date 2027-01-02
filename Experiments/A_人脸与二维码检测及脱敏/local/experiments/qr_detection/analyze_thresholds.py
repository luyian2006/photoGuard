"""Re-score saved YOLO candidates without loading a checkpoint or running detection."""

import argparse
import csv
from itertools import groupby
import json
import math
from pathlib import Path

from evaluate import IOU, ap50, match, ratio, summarize
from prepare import HERE, SMALL_EDGE, digest, require


COMPARISON = HERE / "comparisons/zvz_v8n_vs_opencv_01"
THRESHOLDS = (0.05, 0.10, 0.15, 0.25, 0.35, 0.50, 0.65)


def score_points(ranked, qr, small_gt, negative_images):
    """Emit operating points at distinct scores, including all equal-score boxes."""
    tp = fp = small_tp = negative_fp_boxes = 0
    flagged_negatives = set()
    for threshold, group in groupby(ranked, key=lambda x: x["score"]):
        for p in group:
            tp += p["match"] is not None
            fp += p["match"] is None
            small_tp += p["small"]
            if p["negative"]:
                flagged_negatives.add(p["image_id"])
                negative_fp_boxes += 1
        yield {
            "confidence": threshold, "precision": ratio(tp, tp+fp), "recall": ratio(tp, qr),
            "f1": ratio(2*tp, qr+tp+fp), "tp": tp, "fp": fp, "fn": qr-tp,
            "small_tp": small_tp, "small_gt": small_gt, "small_recall": ratio(small_tp, small_gt),
            "negative_images": negative_images, "negative_fp_images": len(flagged_negatives),
            "negative_fp_boxes": negative_fp_boxes, "negative_fp_image_rate": ratio(len(flagged_negatives), negative_images),
            "negative_fp_boxes_per_image": ratio(negative_fp_boxes, negative_images),
        }


def make_ranked(rows, prediction_key):
    ranked = []
    for row in rows:
        targets = row["targets"]
        for p in match(row["methods"]["yolo"][prediction_key], targets):
            i = p["match"]
            ranked.append({**p, "image_id": row["id"], "negative": not targets,
                           "small": i is not None and targets[i]["shortest_edge_px"] < SMALL_EDGE})
    return sorted(ranked, key=lambda p: -p["score"])


def at_threshold(points, threshold):
    chosen = next((point for point in reversed(points) if point["confidence"] >= threshold), None)
    if chosen is None:
        chosen = {key: 0 for key in points[0]}
        chosen.update(fn=points[0]["tp"]+points[0]["fn"], small_gt=points[0]["small_gt"],
                      negative_images=points[0]["negative_images"])
    return {**chosen, "confidence": threshold}


def write_csv(path, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plot(output, points, selected, ap):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    for kind, x_key, y_key, title, labels, color in (
        ("pr_curve", "recall", "precision", "ZVZ Valid | Precision–Recall",
         ("Recall at IoU ≥ 0.50", "Precision"), "#136984"),
        ("f1_confidence_curve", "confidence", "f1", "ZVZ Valid | F1 by confidence",
         ("Confidence threshold", "F1 at IoU ≥ 0.50"), "#603d93"),
    ):
        fig, ax = plt.subplots(figsize=(8.1, 4.7), dpi=150, layout="constrained")
        ordered = points if kind == "pr_curve" else list(reversed(points))
        ax.step([p[x_key] for p in ordered], [p[y_key] for p in ordered], where="pre",
                color=color, linewidth=1.5, label="Saved post-NMS candidates")
        ax.scatter([p[x_key] for p in selected], [p[y_key] for p in selected], c="#e2842f", s=26, zorder=4)
        ref = next(p for p in selected if p["confidence"] == 0.25)
        ax.scatter([ref[x_key]], [ref[y_key]], c="#aa3345", s=47, zorder=5, label="0.25 working point")
        ax.set(xlim=(0, 1.01), ylim=(0, 1.04), xlabel=labels[0], ylabel=labels[1], title=title)
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        if kind == "pr_curve":
            ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
            ax.text(.025, .065, f"AP50  {ap:.2%}", transform=ax.transAxes, color=color)
        ax.grid(alpha=.23)
        ax.legend(loc="lower left" if kind == "f1_confidence_curve" else "lower center")
        fig.savefig(output / f"{kind}.png")
        plt.close(fig)


def analyze(source, output):
    raw = json.loads(source.read_text(encoding="utf-8"))
    rows, config = raw["images"], raw["configuration"]
    stored = config["yolo"]
    require(config["mode"] == "full" and config["matching_iou"] == IOU
            and config["small_polygon_edge_px"] == SMALL_EDGE, "Unexpected comparison scope or matching protocol")
    require(stored["confidence"] == 0.25 and stored["ap_confidence_floor"] <= min(THRESHOLDS),
            "The saved score floor does not cover the requested analysis")
    qr = sum(len(r["targets"]) for r in rows)
    small = sum(t["shortest_edge_px"] < SMALL_EDGE for r in rows for t in r["targets"])
    negatives = sum(not r["targets"] for r in rows)
    require((len(rows), qr, small, negatives) == (313, 49, 10, 274), "Unexpected validation snapshot")
    require(len({r["id"] for r in rows}) == len(rows), "Duplicate image IDs")
    ranked = make_ranked(rows, "ap_predictions")
    points = list(score_points(ranked, qr, small, negatives))
    sweep = [at_threshold(points, t) for t in THRESHOLDS]
    ranked_ap = ap50(ranked, qr)
    cached = summarize(rows, "yolo", 0.25)
    original = json.loads((source.parent / "metrics.json").read_text(encoding="utf-8"))["metrics"]["yolo"]
    require(math.isclose(cached["ap50"], ranked_ap, abs_tol=1e-12) and cached == original,
            "Cached predictions or recorded metrics did not reproduce the original report")
    original_boxes = [r["methods"]["yolo"]["predictions"] for r in rows]
    filtered_boxes = [[p for p in r["methods"]["yolo"]["ap_predictions"] if p["score"] >= .25] for r in rows]
    same_boxes = sum(a == b for a, b in zip(original_boxes, filtered_boxes))
    for t in THRESHOLDS:
        # Explicitly rematch at the seven requested points as a check on prefix matching.
        selected = [dict(r, methods={"yolo": {"predictions": [
            p for p in r["methods"]["yolo"]["ap_predictions"] if p["score"] >= t
        ]}}) for r in rows]
        replay = make_ranked(selected, "predictions")
        actual = at_threshold(points, t)
        require(sum(p["match"] is not None for p in replay) == actual["tp"]
                and len(replay) == actual["tp"]+actual["fp"], f"Prefix and explicit matching differ at {t}")

    fixed = {k: cached[k] for k in ("precision", "recall", "f1", "tp", "fp", "fn")}
    summary = {
        "input": str(source), "input_sha256": digest(source), "nms": stored, "matching_iou": IOU,
        "image_count": len(rows), "gt_qr": qr, "gt_small": small, "negative_images": negatives,
        "ap_candidates": len(ranked), "score_levels": len(points), "ap50": ranked_ap,
        "independent_025_working_pass": fixed, "identical_025_candidate_lists": same_boxes,
        "ap_cache_025": next(p for p in sweep if p["confidence"] == .25),
        "highest_f1_among_requested": max(sweep, key=lambda p: p["f1"]),
        "sweep": sweep,
    }
    output.mkdir(parents=True, exist_ok=False)
    write_csv(output / "threshold_sweep.csv", sweep)
    write_csv(output / "curve_points.csv", points)
    plot(output, points, sweep, ranked_ap)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, default=COMPARISON / "predictions.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.resolve().is_relative_to(args.predictions.resolve().parent),
            "Write the analysis outside the original comparison directory")
    analyze(args.predictions.resolve(), args.output.resolve())
