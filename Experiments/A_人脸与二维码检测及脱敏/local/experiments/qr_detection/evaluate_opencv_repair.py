"""Evaluate the repaired production OpenCV path against a frozen YOLO cache."""

import argparse
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

import cv2

from audit_opencv import DEFAULT_COMPARISON, SAMPLES, qr_detector
from comparison_report import write_csv, write_visuals
from evaluate import IOU, from_corners, match, read_image, summarize
from preflight import check_frozen_data
from prepare import PREPARED, SMALL_EDGE, digest, require


def write_json(path, data):
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def evaluate(args):
    start = perf_counter()
    baseline = json.loads(args.comparison.read_text(encoding="utf8"))
    cfg = baseline["configuration"]
    require(cfg["mode"] == "full" and cfg["matching_iou"] == IOU
            and cfg["small_polygon_edge_px"] == SMALL_EDGE, "Original comparison protocol changed")
    require(digest(PREPARED / "index.json") == cfg["training"]["snapshot_sha256"], "Dataset snapshot changed")
    frozen = check_frozen_data()["splits"]["val"]
    all_rows = baseline["images"]
    require(len(all_rows) == 313 and [(r["id"], r["targets"]) for r in all_rows]
            == [(r["id"], r["targets"]) for r in frozen], "Rows and truth must match the original validation")
    selected = [(r, i) for r, i in zip(all_rows, frozen) if args.full or Path(r["source"]).name in SAMPLES]
    require(args.full or len(selected) == len(SAMPLES), "Could not find the seven named samples")
    cv2.setNumThreads(cfg["cpu_threads"])
    require(not args.output.resolve().is_relative_to(args.comparison.resolve().parent), "Use a new output directory")
    args.output.mkdir(parents=True, exist_ok=False)
    logger = (args.output / "run.log").open("x", encoding="utf8")
    candidates, representatives, true_positives, detected_images = Counter(), Counter(), Counter(), Counter()
    rows, traces = [], []
    try:
        for _, info in selected[:3]:
            qr_detector.detect_qr_codes(read_image(info))
        with (args.output / "progress.jsonl").open("x", encoding="utf8") as progress:
            for number, (cached, info) in enumerate(selected, 1):
                image = read_image(info)
                diag = {}
                native = None if args.full else []
                begin = perf_counter()
                native_regions = qr_detector.detect_qr_codes(image, diag, native_trace=native)
                preds = [{**p, "corners": r["corners"], "detector_bbox": r["bbox"],
                          "source": r["source"], "sources": r["sources"]}
                         for r in native_regions if (p := from_corners(r["corners"], image)) is not None]
                ms = 1000 * (perf_counter() - begin)
                matched = match(preds, cached["targets"])
                candidates.update({"full_image": diag["full_image_count"], "local_crop": diag["local_raw_count"],
                                   "duplicates_removed": diag["duplicates_removed"], "adapter_drops": len(native_regions)-len(preds),
                                   "windows": diag["window_count"], "fine_windows": diag.get("fine_window_count", 0)})
                representatives.update(p["source"] for p in preds)
                true_positives.update(p["source"] for p in matched if p["match"] is not None)
                detected_images.update({p["source"] for p in matched if p["match"] is not None})
                current = {**cached, "methods": {**cached["methods"],
                           "opencv": {"predictions": preds, "matches": matched, "ms": ms, "diagnostics": diag}}}
                rows.append(current)
                progress.write(json.dumps(current, ensure_ascii=False, allow_nan=False) + "\n")
                progress.flush()
                if native is not None:
                    traces.append({"id": cached["id"], "image_shape": list(image.shape), "image_dtype": str(image.dtype),
                                   "c_contiguous": bool(image.flags.c_contiguous), "targets": cached["targets"],
                                   "attempts": native, "diagnostics": diag, "matches": matched})
                matches = [round(p["iou"], 4) for p in matched if p["match"] is not None]
                line = (f"{number}/{len(selected)} {cached['id']} gt={len(cached['targets'])} "
                        f"full={diag['full_image_count']} local={diag['local_raw_count']} "
                        f"boxes={len(preds)} TP={len(matches)} iou={matches} ms={ms:.2f}")
                logger.write(line + "\n")
                logger.flush()
                if not args.full or number % 25 == 0 or number == len(selected):
                    print(line, flush=True)
        counts = {"images": len(rows), "qr": sum(len(r["targets"]) for r in rows),
                  "negatives": sum(not r["targets"] for r in rows),
                  "small": sum(t["shortest_edge_px"] < SMALL_EDGE for r in rows for t in r["targets"])}
        if args.full:
            require(tuple(counts.values()) == (313, 49, 274, 10), "Unexpected full validation populations")
        current_cfg = {**cfg, "mode": "full" if args.full else "sample", "evaluated": counts,
                       "yolo_predictions_reused": True, "repaired_opencv_name": qr_detector.DETECTOR_NAME,
                       "repaired_source_sha256": digest(Path(qr_detector.__file__)), "opencv_version": cv2.__version__,
                       "input_cache_sha256": digest(args.comparison), "opencv_timing_includes_trace": not args.full}
        metrics = {name: summarize(rows, name, cfg["yolo"]["confidence"]) for name in ("yolo", "opencv")}
        if args.full:
            original = json.loads((args.comparison.parent/"metrics.json").read_text(encoding="utf8"))["metrics"]
            require(metrics["yolo"] == original["yolo"], "Frozen YOLO reference did not reproduce")
            metrics["opencv_original"] = original["opencv"]
        contributions = {"per_view_accepted_before_dedup": dict(candidates),
                         "final_by_representative_source": dict(representatives),
                         "matched_by_representative_source": dict(true_positives),
                         "image_tp_by_representative_source": dict(detected_images)}
        if traces:
            write_json(args.output / "native_trace.json", traces)
        write_json(args.output / "predictions.json", {"configuration": current_cfg, "images": rows})
        write_csv(args.output, metrics)
        cases = write_visuals(args.output, rows)
        current_cfg["evaluation_seconds"] = perf_counter() - start
        write_json(args.output / "metrics.json", {"configuration": current_cfg, "metrics": metrics, "contributions": contributions})
        logger.write(json.dumps({"metrics": metrics, "contributions": contributions,
                                 "wall_seconds": current_cfg["evaluation_seconds"]}) + "\n")
        print(json.dumps({"metrics": metrics, "contributions": contributions,
                          "case_counts": {k: len(v) for k,v in cases.items()},
                          "wall_seconds": current_cfg["evaluation_seconds"]}, indent=2), flush=True)
    finally:
        logger.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--sample", action="store_true")
    mode.add_argument("--full", action="store_true")
    parser.add_argument("--comparison", type=Path, default=DEFAULT_COMPARISON)
    parser.add_argument("--output", type=Path, required=True)
    evaluate(parser.parse_args())
