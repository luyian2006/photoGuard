"""Evaluate detection on the frozen ZVZ validation set with a common IoU rule."""

import argparse
import json
from pathlib import Path
import re
import statistics
import sys
from time import perf_counter

import cv2
import numpy as np

from prepare import HERE, PREPARED, PROJECT, SMALL_EDGE, digest, require, verify
from runtime import environment, require_runtime, require_weights


IOU = 0.50
SCORE_FLOOR = 0.001


def iou(a, b):
    intersection = max(0., min(a[2], b[2]) - max(a[0], b[0])) * max(0., min(a[3], b[3]) - max(a[1], b[1]))
    return intersection / ((a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - intersection)


def match(predictions, targets):
    """Score-descending one-to-one match; unscored boxes tie by best available overlap."""
    ranked = sorted(predictions, key=lambda p: (
        -(p["score"] if p["score"] is not None else 0.),
        -max((iou(p["xyxy"], t["xyxy"]) for t in targets), default=0.),
    ))
    remaining = set(range(len(targets)))
    scored = []
    for p in ranked:
        idx = max(sorted(remaining), key=lambda i: iou(p["xyxy"], targets[i]["xyxy"]), default=None)
        overlap = iou(p["xyxy"], targets[idx]["xyxy"]) if idx is not None else 0.
        if overlap < IOU:
            idx = None
        if idx is not None:
            remaining.remove(idx)
        scored.append({**p, "match": idx, "iou": overlap})
    return scored


def ratio(n, d):
    return n / d if d else 0.


def ap50(scored, target_count):
    tp = 0
    points = []
    for seen, item in enumerate(sorted(scored, key=lambda p: -p["score"]), 1):
        tp += item["match"] is not None
        points.append((tp / target_count, tp / seen))
    return sum(max((p for r, p in points if r >= step / 100), default=0.) for step in range(101)) / 101


def summarize(rows, method, threshold):
    positive = detected = all_detected = negatives = false_positive_images = negative_boxes = 0
    tp = fp = total = small_tp = small_total = 0
    all_scored, times = [], []
    for row in rows:
        targets = row["targets"]
        result = row["methods"][method]
        times.append(result["ms"])
        matches = result["matches"]
        all_scored.extend(result.get("ap_matches", matches))
        active = [p for p in matches if p["score"] is None or p["score"] >= threshold]
        matched = {p["match"] for p in active if p["match"] is not None}
        count = len(matched)
        total += len(targets)
        tp += count
        fp += len(active) - count
        small = {i for i, t in enumerate(targets) if t["shortest_edge_px"] < SMALL_EDGE}
        small_total += len(small)
        small_tp += len(small & matched)
        if targets:
            positive += 1
            detected += count > 0
            all_detected += count == len(targets)
        else:
            negatives += 1
            false_positive_images += bool(active)
            negative_boxes += len(active)
    precision, recall = ratio(tp, tp + fp), ratio(tp, total)
    return {
        "precision": precision, "recall": recall, "f1": ratio(2 * precision * recall, precision + recall),
        "ap50": ap50(all_scored, total) if method == "yolo" else None,
        "tp": tp, "fp": fp, "fn": total - tp,
        "positive_images": positive, "detected_positive_images": detected,
        "detection_success_rate": ratio(detected, positive), "all_codes_detected_images": all_detected,
        "all_codes_detection_rate": ratio(all_detected, positive),
        "small_qr": {"gt": small_total, "tp": small_tp, "recall": ratio(small_tp, small_total)},
        "negatives": {"images": negatives, "false_positive_images": false_positive_images,
                      "false_positive_rate": ratio(false_positive_images, negatives), "false_positive_boxes": negative_boxes,
                      "boxes_per_negative": ratio(negative_boxes, negatives)},
        "inference_ms": {"mean": statistics.fmean(times), "p50": statistics.median(times),
                         "p95": float(np.percentile(times, 95)), "images": len(times)},
    }


def clipped_box(values, image):
    h, w = image.shape[:2]
    box = np.clip(np.asarray(values, dtype=float), [0, 0, 0, 0], [w, h, w, h])
    if np.isfinite(values).all() and box[2] > box[0] and box[3] > box[1]:
        return box.tolist()
    return None


def from_corners(corners, image):
    points = np.asarray(corners, dtype=float).reshape(4, 2)
    box = clipped_box(np.r_[points.min(axis=0), points.max(axis=0)], image)
    return {"xyxy": box, "score": None} if box is not None else None


def read_image(row):
    path = PREPARED / row["image"]
    image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    require(image is not None and image.shape[:2] == (row["height"], row["width"]), f"Could not read {path}")
    return image


def evaluate(args):
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.name) is not None, "Invalid evaluation name")
    require(SCORE_FLOOR <= args.conf <= 1. and args.threads > 0, "Invalid confidence or thread count")
    require(args.device == "cpu" or args.device.isdecimal(), "Use cpu or a single GPU index")
    output = HERE / "evaluations" / args.name
    require(not output.exists(), f"Evaluation already exists: {output}. Choose a new name.")
    rows = verify()["splits"]["val"]
    weights = require_weights(args.weights)
    require_runtime()
    import torch
    from ultralytics import YOLO

    sys.path.insert(0, str(PROJECT))
    from algorithms.qr_detector import detect_qr_codes

    model = YOLO(str(weights), task="detect")
    require(dict(model.names) == {0: "QRCode"}, "Expected a trained single-class QRCode checkpoint")
    cv2.setNumThreads(args.threads)
    torch.set_num_threads(args.threads)

    def yolo(image):
        result = model.predict(source=image, imgsz=640, batch=1, conf=SCORE_FLOOR, iou=0.70,
                               max_det=300, device=args.device, half=False, verbose=False, save=False)[0]
        boxes = result.boxes.data.detach().cpu().numpy()
        out = []
        for x0, y0, x1, y1, score, _category in boxes:
            box = clipped_box([x0, y0, x1, y1], image)
            if box is not None:
                out.append({"xyxy": box, "score": float(score)})
        return out

    def opencv(image):
        found, points = cv2.QRCodeDetector().detectMulti(image)
        if not found or points is None:
            return []
        return [p for corners in points if (p := from_corners(corners, image)) is not None]

    def photoguard(image):
        return [p for region in detect_qr_codes(image)
                if (p := from_corners(region["corners"], image)) is not None]

    methods = {"yolo": yolo, "opencv_full": opencv, "photoguard_opencv": photoguard}
    for row in rows[:5]:
        image = read_image(row)
        for method in methods.values():
            method(image)
    records = []
    output.mkdir(parents=True, exist_ok=False)
    with (output / "per_image.jsonl").open("x", encoding="utf-8") as stream:
        for index, row in enumerate(rows, 1):
            image = read_image(row)
            record = {"id": row["id"], "targets": row["targets"], "methods": {}}
            for name, method in methods.items():
                start = perf_counter()
                predicted = method(image)
                elapsed = 1000 * (perf_counter() - start)
                record["methods"][name] = {"ms": elapsed, "matches": match(predicted, row["targets"])}
            records.append(record)
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            if index % 50 == 0 or index == len(rows):
                print(f"Validation: {index}/{len(rows)}", flush=True)
    result = {
        "environment": environment(), "weights": str(weights), "weights_sha256": digest(weights),
        "dataset_sha256": digest(PREPARED / "index.json"), "split": "val", "iou": IOU,
        "confidence": args.conf, "ap_score_floor": SCORE_FLOOR, "small_edge_px": SMALL_EDGE,
        "yolo_device": args.device, "opencv_device": "cpu", "cpu_threads": args.threads, "warmup_images": 5,
        "metrics": {name: summarize(records, name, args.conf) for name in methods},
    }
    with (output / "metrics.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
    print(json.dumps(result["metrics"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--threads", type=int, default=4)
    evaluate(parser.parse_args())
