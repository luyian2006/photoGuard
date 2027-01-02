"""Attribute first-round cached errors with frozen annotations and contact sheets."""

import argparse
from collections import Counter
import csv
from pathlib import Path

from PIL import Image, ImageDraw

from comparison_report import font
from evaluate import iou
from prepare import PREPARED, digest, require
from train import write_json
from v2_common import FIRST_CACHE_SHA, FIRST_COMPARISON, frozen_index, load_json, new_under_root, original_records


TWO_D = {"Aztec", "DataMatrix", "PDF417"}
CATEGORIES = {"linear_barcode", "stacked_barcode", "qr_like", "text", "document_texture",
              "ordinary_pattern", "possible_unlabelled_qr", "localization_error", "duplicate_prediction", "uncertain"}


def box_of(points):
    x, y = zip(*points)
    return [min(x), min(y), max(x), max(y)]


def coverage(pred, other):
    x0, y0, x1, y1 = pred
    return (max(0, min(x1, other[2])-max(x0, other[0])) * max(0, min(y1, other[3])-max(y0, other[1]))
            / ((x1-x0)*(y1-y0)))


def classify(box, objects):
    choices = [(coverage(box, box_of(o["polygon_xy"])), o["class_name"], iou(box, box_of(o["polygon_xy"])))
               for o in objects if o["class_name"] != "QRCode" and o["polygon_xy"]
               and o["bbox_xyxy_from_polygon"][0] < o["bbox_xyxy_from_polygon"][2]
               and o["bbox_xyxy_from_polygon"][1] < o["bbox_xyxy_from_polygon"][3]]
    if not choices:
        return "uncertain", "", 0.0, 0.0
    frac, kind, score = max(choices)
    cat = "qr_like" if kind in TWO_D-{"PDF417"} else "stacked_barcode" if kind == "PDF417" else "linear_barcode"
    return (cat if frac >= .60 else "uncertain"), kind, frac, score


def contact_sheets(output, cases, cols=5, per_sheet=25):
    for start in range(0, len(cases), per_sheet):
        page = cases[start:start+per_sheet]
        w, h = 220, 150
        canvas = Image.new("RGB", (cols*w, ((len(page)+cols-1)//cols)*h), "#182130")
        draw = ImageDraw.Draw(canvas)
        for i, case in enumerate(page):
            x, y = (i % cols)*w, (i//cols)*h
            a,b,c,d = case["box"]
            pad = max(10, int(max(c-a,d-b)*.22))
            with Image.open(PREPARED / case["image"]) as source:
                bounds = (max(0,int(a)-pad), max(0,int(b)-pad),
                          min(source.width,int(c)+pad+1), min(source.height,int(d)+pad+1))
                image = source.convert("RGB").crop(bounds)
            scale = min((w-14)/image.width, (h-32)/image.height)
            image = image.resize((max(1,round(image.width*scale)), max(1,round(image.height*scale))), Image.Resampling.LANCZOS)
            ox, oy = x+(w-image.width)//2, y+22
            canvas.paste(image, (ox,oy))
            draw.rectangle((ox+(a-bounds[0])*scale,oy+(b-bounds[1])*scale,
                            ox+(c-bounds[0])*scale,oy+(d-bounds[1])*scale), outline="#ffa54d",width=2)
            draw.text((x+5,y+3), f"{case['case_id']}  {Path(case['source']).stem}  {case['score']:.2f}",
                      fill="white", font=font(11))
        canvas.save(output / f"contacts_{start//per_sheet+1:02}.png")


def analyze(output, review=None):
    frozen_index()
    source = FIRST_COMPARISON / "predictions.json"
    require(digest(source) == FIRST_CACHE_SHA, "First-round prediction cache changed")
    rows = load_json(source)["images"]
    objects = original_records("val")
    cases, misses = [], []
    for row in rows:
        yolo = row["methods"]["yolo"]
        targets = row["targets"]
        hit = {p["match"] for p in yolo["matches"] if p["match"] is not None}
        for p in yolo["matches"]:
            if p["match"] is not None:
                continue
            cat, kind, frac, other_iou = classify(p["xyxy"], objects[row["id"]]["objects"])
            overlaps = [iou(t["xyxy"], p["xyxy"]) for t in targets]
            if max(overlaps, default=0) >= .5:
                cat = "duplicate_prediction"
            cases.append(dict(case_id=f"FP{len(cases)+1:03}", id=row["id"], image=row["image"], source=row["source"],
                              negative=not targets, score=p["score"], box=p["xyxy"], inferred=cat,
                              annotated_type=kind, annotation_coverage=frac, annotation_iou=other_iou,
                              best_qr_iou=max(overlaps, default=0.)))
        for i, t in enumerate(targets):
            if i not in hit:
                ranked = [(p["score"], iou(p["xyxy"], t["xyxy"])) for p in yolo["ap_predictions"]]
                best = max((pair for pair in ranked if pair[1] >= .5), default=(None,None))
                misses.append({"id": row["id"], "source": row["source"], "shortest_edge_px": t["shortest_edge_px"],
                               "box": t["xyxy"], "best_overlapping_score": best[0], "iou_at_that_score": best[1],
                               "best_working_point_iou": max((iou(p["xyxy"],t["xyxy"]) for p in yolo["predictions"]),default=None)})
    require((len(cases), sum(c["negative"] for c in cases), len(misses)) == (122,108,2), "Incorrect validation baseline")
    decisions = {}
    if review:
        with review.open(encoding="utf-8-sig", newline="") as stream:
            for r in csv.DictReader(stream):
                require(r["case_id"] not in decisions and r["category"] in CATEGORIES, "Invalid visual judgement")
                decisions[r["case_id"]] = (r["category"],r["evidence"])
        require(set(decisions) <= {c["case_id"] for c in cases}, "Unknown visual judgement ID")
    output = new_under_root(output)
    for c in cases:
        c["category"],c["evidence"] = decisions.get(c["case_id"], (c["inferred"], "annotation_overlap" if c["inferred"] != "uncertain" else "unresolved"))
    with (output/"false_positives.csv").open("x",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(cases[0]))
        writer.writeheader()
        writer.writerows(cases)
    contact_sheets(output, cases)
    write_json(output/"summary.json", {"counts": Counter(c["category"] for c in cases),
                                       "counts_negative": Counter(c["category"] for c in cases if c["negative"]),
                                       "annotations_only": Counter(c["inferred"] for c in cases),
                                       "visual_judgements": len(decisions), "false_negatives": misses})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--review", type=Path)
    a = parser.parse_args()
    analyze(a.output, a.review)
