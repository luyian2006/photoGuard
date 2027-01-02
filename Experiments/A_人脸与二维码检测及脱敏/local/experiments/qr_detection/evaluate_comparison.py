"""Compare the frozen first YOLO run with PhotoGuard's production OpenCV detector."""

import argparse
import json
import logging
from pathlib import Path
import re
import sys
from time import perf_counter

import cv2

from comparison_report import write_artifacts
from evaluate import IOU, SCORE_FLOOR, clipped_box, from_corners, match, read_image, summarize
from preflight import check_frozen_data
from prepare import HERE, PREPARED, PROJECT, SMALL_EDGE, digest, require
from runtime import environment, require_runtime, require_weights


TRAIN_RUN = HERE / "runs/zvz_v8n_01"
OUTPUTS = HERE / "comparisons"
CONFIDENCE = 0.25
NMS = dict(imgsz=640, batch=1, iou=0.70, max_det=300, agnostic_nms=False, classes=[0], half=False)
LOGGER = logging.getLogger("qr_comparison")


def select_smoke(rows):
    def is_small(row):
        return any(t["shortest_edge_px"] < SMALL_EDGE for t in row["targets"])

    large = sorted((r for r in rows if r["targets"] and not is_small(r)),
                   key=lambda r: -max(t["shortest_edge_px"] for t in r["targets"]))
    return ([r for r in rows if is_small(r)][:2] +
            large[:2] + [r for r in rows if not r["targets"]][:2])


def capture_training(checkpoint):
    run = json.loads((TRAIN_RUN / "run.json").read_text(encoding="utf-8"))
    actual = json.loads((TRAIN_RUN / "actual.json").read_text(encoding="utf-8"))
    finish = json.loads((TRAIN_RUN / "finished.json").read_text(encoding="utf-8"))
    index_hash = digest(PREPARED / "index.json")
    require(run["dataset_sha256"] == index_hash, "Training and evaluation dataset snapshots differ.")
    stop = re.search(r"Best results observed at epoch (\d+)", (TRAIN_RUN / "train.log").read_text(encoding="utf-8"))
    return {"name": TRAIN_RUN.name, "args": actual["args"], "gpu": actual["gpu"],
            "last_completed_epoch": finish["last_completed_epoch"],
            "best_epoch_in_log": int(stop[1]) if stop else None,
            "snapshot_sha256": index_hash, "weights_sha256": digest(checkpoint),
            "pretrained_sha256": run["weights_sha256"]}


def prediction_functions(device, threads, checkpoint):
    require_runtime()
    import torch
    from ultralytics import YOLO
    from ultralytics.utils import LOGGER as ultralytics_log

    for handler in LOGGER.handlers:
        if isinstance(handler, logging.FileHandler):
            ultralytics_log.addHandler(handler)
    sys.path.insert(0, str(PROJECT))
    from algorithms import qr_detector

    cv2.setNumThreads(threads)
    torch.set_num_threads(threads)
    model = YOLO(str(checkpoint), task="detect")
    require(model.task == "detect" and dict(model.names) == {0: "QRCode"},
            "Expected the frozen single-class QRCode best.pt.")

    def yolo(image, confidence):
        result = model.predict(source=image, **NMS, conf=confidence, device=device, verbose=False, save=False)[0]
        boxes = result.boxes.data.detach().cpu().numpy()
        return [{"xyxy": rect, "raw_xyxy": [float(x0), float(y0), float(x1), float(y1)],
                 "score": float(score), "category_id": int(category)}
                for x0, y0, x1, y1, score, category in boxes
                if (rect := clipped_box([x0, y0, x1, y1], image)) is not None]

    def opencv(image, diagnostics):
        regions = qr_detector.detect_qr_codes(image, diagnostics=diagnostics)
        return [{**pred, "corners": r["corners"], "detector_bbox": r["bbox"],
                 "source": r["source"], "sources": r["sources"]}
                for r in regions if (pred := from_corners(r["corners"], image)) is not None]

    params = {
        "source": "algorithms.qr_detector.detect_qr_codes",
        "source_sha256": digest(Path(qr_detector.__file__)),
        "window_size": qr_detector.WINDOW_SIZE, "overlap": qr_detector.OVERLAP,
        "max_windows": qr_detector.MAX_WINDOWS, "dedup_polygon_iou": qr_detector.DEDUP_IOU,
    }
    return yolo, opencv, params


def elapsed(call, *args):
    start = perf_counter()
    value = call(*args)
    return value, 1000 * (perf_counter() - start)


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")


def run(args, output):
    started = perf_counter()
    if args.full:
        LOGGER.info("Full frozen validation requested by the launcher.")
    else:
        LOGGER.info("Smoke only; no full validation metrics will be published.")
    checkpoint = require_weights(TRAIN_RUN / "weights/best.pt")
    training = capture_training(checkpoint)
    index = check_frozen_data()
    summary = index["summary"]["val"]
    require((summary["images"], summary["qr"], summary["negatives"], summary["small"]) == (313, 49, 274, 10),
            f"Unexpected validation snapshot: {summary}")
    rows = index["splits"]["val"] if args.full else select_smoke(index["splits"]["val"])
    require(args.full or len(rows) == 6, "Smoke must use exactly six images.")
    yolo, opencv, baseline = prediction_functions(args.device, args.threads, checkpoint)
    config = {
        "mode": "full" if args.full else "smoke", "validation_snapshot": summary,
        "environment": environment(), "weights": str(checkpoint), "training": training,
        "matching_iou": IOU, "small_polygon_edge_px": SMALL_EDGE,
        "yolo": {**NMS, "confidence": CONFIDENCE, "ap_confidence_floor": SCORE_FLOOR, "device": args.device},
        "opencv": {**baseline, "device": "cpu"}, "cpu_threads": args.threads, "warmup_images": 3,
    }
    LOGGER.info("Configuration: %s", json.dumps(config, ensure_ascii=True))
    for row in select_smoke(index["splits"]["val"])[:3]:
        image = read_image(row)
        yolo(image, CONFIDENCE)
        yolo(image, SCORE_FLOOR)
        opencv(image, {})

    records = []
    with (output / "progress.jsonl").open("x", encoding="utf-8") as journal:
        for i, row in enumerate(rows, 1):
            image = read_image(row)
            diagnostics = {}
            yolo_boxes, yolo_ms = elapsed(yolo, image, CONFIDENCE)
            cv_boxes, cv_ms = elapsed(opencv, image, diagnostics)
            ap_boxes, ap_ms = elapsed(yolo, image, SCORE_FLOOR)
            targets = row["targets"]
            record = {
                "id": row["id"], "image": row["image"], "source": row["source"], "targets": targets,
                "methods": {
                    "yolo": {"predictions": yolo_boxes, "matches": match(yolo_boxes, targets),
                             "ms": yolo_ms, "ap_predictions": ap_boxes, "ap_matches": match(ap_boxes, targets),
                             "ap_ms": ap_ms},
                    "opencv": {"predictions": cv_boxes, "matches": match(cv_boxes, targets),
                               "ms": cv_ms, "diagnostics": diagnostics},
                },
            }
            records.append(record)
            journal.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
            journal.flush()
            LOGGER.debug("%d/%d %s QR=%d YOLO=%d %.1f ms OpenCV=%d %.1f ms AP=%d %.1f ms",
                         i, len(rows), row["id"], len(targets), len(yolo_boxes), yolo_ms, len(cv_boxes), cv_ms,
                         len(ap_boxes), ap_ms)
            if i % 25 == 0 or i == len(rows):
                LOGGER.info("Processed %d/%d images", i, len(rows))

    require(digest(checkpoint) == training["weights_sha256"], "Checkpoint changed during evaluation.")
    require(digest(PROJECT / "algorithms/qr_detector.py") == baseline["source_sha256"],
            "OpenCV implementation changed during evaluation.")
    metrics = {m: summarize(records, m, CONFIDENCE) for m in ("yolo", "opencv")}
    measured = {"images": len(records), "qr": sum(len(r["targets"]) for r in records),
                "negatives": sum(not r["targets"] for r in records),
                "small": sum(m["shortest_edge_px"] < SMALL_EDGE for r in records for m in r["targets"])}
    config["evaluated"] = measured
    config["runtime_seconds_before_artifacts"] = perf_counter() - started
    config["ap_pass_mean_ms"] = sum(r["methods"]["yolo"]["ap_ms"] for r in records) / len(records)
    write_json(output / "predictions.json", {"configuration": config, "images": records})
    write_json(output / "metrics.json", {"configuration": config, "metrics": metrics})
    published = write_artifacts(output, config, metrics, records)
    LOGGER.info("Completed %s in %.1f s. Published main report: %s", config["mode"], perf_counter() - started, published)
    LOGGER.info("Artifacts: %s", output.relative_to(HERE))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--full", action="store_true")
    scope.add_argument("--smoke", action="store_true")
    parser.add_argument("--name", required=True)
    parser.add_argument("--device", choices=("cpu",), default="cpu", help="Both methods use CPU for comparable timing.")
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.name) is not None, "Invalid evaluation name")
    require(args.threads > 0, "Thread count must be positive.")
    require(OUTPUTS.resolve() == OUTPUTS, "The comparison output root must remain inside the experiment.")
    output = OUTPUTS / args.name
    output.mkdir(parents=True, exist_ok=False)

    LOGGER.setLevel(logging.DEBUG)
    LOGGER.propagate = False
    for handler, level in ((logging.FileHandler(output / "run.log", mode="x", encoding="utf-8"), logging.DEBUG),
                           (logging.StreamHandler(), logging.INFO)):
        handler.setLevel(level)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        LOGGER.addHandler(handler)
    try:
        run(args, output)
    except BaseException:
        LOGGER.exception("Comparison stopped before completion.")
        raise


if __name__ == "__main__":
    main()
