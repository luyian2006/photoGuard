"""Recall-first evaluation. Inference is opt-in via --run. Other modes read saved boxes."""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import fmean, median
from time import perf_counter

from build_qr_v2_data import verify_v2
from evaluate import IOU, SCORE_FLOOR, ap50, match, ratio, read_image
from evaluate_comparison import NMS, prediction_functions
from prepare import PREPARED, SMALL_EDGE, digest, require
from runtime import environment, require_weights
from train import write_json
from train_qr_v2 import run_path
from v2_common import (FIRST_CACHE_SHA, FIRST_COMPARISON, FROZEN_INDEX_SHA, REPAIRED_METRICS,
                       V2_DATA, frozen_index, load_json, new_under_root)


THRESHOLDS = (.005, .01, .025, .05, .10, .25)
REPAIRED_CACHE_SHA = "6a3c358e2394f95de74a24ec93989dc1debdf8ca8aedfb68d4b8fa2ad0a1c0dc"


def coverage(gt, boxes):
    """Continuous union of intersections with the frozen GT rectangle."""
    a,b,c,d = gt
    clipped = [(max(a,x),max(b,y),min(c,z),min(d,w)) for x,y,z,w in boxes]
    clipped = [r for r in clipped if r[0]<r[2] and r[1]<r[3]]
    edges = sorted({x for r in clipped for x in (r[0],r[2])})
    area = 0.
    for left,right in zip(edges,edges[1:]):
        end = b
        for lo,hi in sorted((y,w) for x,y,z,w in clipped if x<=left and z>=right):
            area += (right-left)*max(0.,hi-max(end,lo))
            end = max(end,hi)
    return min(1.,area/((c-a)*(d-b)))


def score(rows, method, key, threshold):
    tp=fp=qr=small=small_tp=neg=neg_fp_images=neg_boxes=cover95=cover100=0
    numbers, details = [], []
    for row in rows:
        gt=row["targets"]
        preds=[p for p in row["methods"][method][key] if threshold is None or p["score"]>=threshold]
        hits={p["match"] for p in match(preds,gt) if p["match"] is not None}
        qr+=len(gt)
        tp+=len(hits)
        fp+=len(preds)-len(hits)
        numbers.append(len(preds))
        if not gt:
            neg+=1
            neg_fp_images+=bool(preds)
            neg_boxes+=len(preds)
        boxes=[p["xyxy"] for p in preds]
        for i,t in enumerate(gt):
            tiny=t["shortest_edge_px"]<SMALL_EDGE
            small+=tiny
            small_tp+=tiny and i in hits
            value=coverage(t["xyxy"],boxes)
            cover95+=value>=.95-1e-12
            cover100+=value>=1.-1e-12
            details.append({"id":row["id"],"gt_index":i,"small":tiny,"iou_match":i in hits,"coverage":value})
    result={"threshold":threshold, "images":len(rows), "gt":qr,"tp":tp,"fp":fp,"fn":qr-tp,
            "precision":ratio(tp,tp+fp),"recall":ratio(tp,qr),"f1":ratio(2*tp,qr+tp+fp),
            "small_tp":small_tp,"small_gt":small,"small_recall":ratio(small_tp,small),
            "coverage95_count":cover95,"coverage95_rate":ratio(cover95,qr),"below95_count":qr-cover95,
            "not_fully_covered_count":qr-cover100, "fp_mean_per_image":ratio(fp,len(rows)),
            "boxes_mean":fmean(numbers),"boxes_median":median(numbers),
            "boxes_p95":sorted(numbers)[math.ceil(.95*len(numbers))-1],
            "negative_images":neg,"negative_fp_images":neg_fp_images,
            "negative_fp_image_rate":ratio(neg_fp_images,neg),
            "negative_fp_mean":ratio(neg_boxes,neg)}
    return result,details


def same_validation(rows, index):
    require([(r["id"],r["image"],r["targets"]) for r in rows]
            == [(r["id"],r["image"],r["targets"]) for r in index],
            "Prediction rows differ from the frozen validation set")
    require((len(rows),sum(not r["targets"] for r in rows),sum(len(r["targets"]) for r in rows))
            ==(313,274,49),"Invalid validation populations")


def expected_protocol():
    return {"floor":SCORE_FLOOR,"nms":NMS,"device":"cpu","threads":4,"iou":IOU,
            "dataset_index_sha256":FROZEN_INDEX_SHA}


def frozen_comparisons(index):
    p=FIRST_COMPARISON/"predictions.json"
    c=REPAIRED_METRICS.parent/"predictions.json"
    require(digest(p)==FIRST_CACHE_SHA and digest(c)==REPAIRED_CACHE_SHA,"Frozen benchmark cache changed")
    first,cv=load_json(p),load_json(c)
    for d in (first,cv):
        same_validation(d["images"],index)
    first_config=first["configuration"]
    y=first_config["yolo"]
    require(y["ap_confidence_floor"] <= min(THRESHOLDS) and
            (y["ap_confidence_floor"],y["device"],first_config["cpu_threads"],first_config["matching_iou"],
             first_config["small_polygon_edge_px"])==(SCORE_FLOOR,"cpu",4,IOU,SMALL_EDGE)
            and all(y[k]==v for k,v in NMS.items()),
            "First-round cache settings cannot support this comparison")
    return first["images"],cv["images"]


def summarize_sweep(out, sources):
    table, selected, timing = [], [], {}
    for label,rows,method,key,thresholds in sources:
        ap = (ap50([p for r in rows for p in match(r["methods"][method][key],r["targets"])],
                   sum(len(r["targets"]) for r in rows)) if method=="yolo" else None)
        timing_key={"yolo_v1":"ap_ms","yolo_v2":"ms_at_floor","opencv_repaired":"ms"}[label]
        times=[r["methods"][method][timing_key] for r in rows]
        timing[label]={"mean_ms":fmean(times),"median_ms":median(times),
                       "confidence_floor":SCORE_FLOOR if method=="yolo" else None}
        for threshold in thresholds:
            stats,gt = score(rows,method,key,threshold)
            table.append({"model":label,**stats,"ap50":ap})
            selected.append({"model":label,"threshold":threshold,"ground_truth":gt})
    with (out/"thresholds.csv").open("x",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    write_json(out/"coverage.json", selected)
    write_json(out/"metrics.json", {"protocol":expected_protocol(),"threshold_metrics":table,"inference_timing":timing})


def predict(run, out, rows):
    verify_v2()
    train=load_json(run/"run.json")
    require(train["dataset_sha256"]==digest(V2_DATA/"snapshot.json"),"Run and V2 data differ")
    execution=load_json(run/"v2_execution.json")
    require(load_json(run/"finished.json")["state"]=="completed"
            and execution["state"]=="completed","Use a completed V2 run")
    weights=require_weights(run/"weights/best.pt")
    weight_sha=digest(weights)
    require(weight_sha==execution["best_sha256"],"The completed V2 best checkpoint has changed")
    yolo,_,_=prediction_functions("cpu",4,weights)
    for r in rows[:3]:
        yolo(read_image(r),SCORE_FLOOR)
    results=[]
    with (out/"progress.jsonl").open("x",encoding="utf8") as stream:
        for i,r in enumerate(rows,1):
            require(digest(PREPARED/r["image"])==r["image_sha256"],f"Validation pixels changed at {r['id']}")
            image=read_image(r)
            start=perf_counter()
            boxes=yolo(image,SCORE_FLOOR)
            ms=(perf_counter()-start)*1000
            row={k:r[k] for k in ("id","source","image","targets")}
            row["methods"]={"yolo":{"ap_predictions":boxes,"ms_at_floor":ms}}
            results.append(row)
            stream.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n")
            stream.flush()
            if i%25==0 or i==len(rows):
                print(f"Evaluation: {i}/{len(rows)}",flush=True)
    require(digest(weights)==weight_sha,"Checkpoint changed during evaluation")
    write_json(out/"predictions.json",{"protocol":expected_protocol(),"weights_sha256":weight_sha,
                                      "environment":environment(),"images":results})
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--run",help="Launch full evaluation of a completed V2 run")
    modes.add_argument("--cached",type=Path,help="Re-score a V2 predictions.json without inference")
    modes.add_argument("--baseline-only",action="store_true",help="Compute frozen V1/OpenCV results from cache")
    parser.add_argument("--output",required=True,type=Path)
    a=parser.parse_args()
    require((SCORE_FLOOR,IOU,SMALL_EDGE,NMS["imgsz"],NMS["iou"],NMS["max_det"],NMS["batch"],NMS["half"],
             NMS["agnostic_nms"],NMS["classes"])==(.001,.5,32,640,.7,300,1,False,False,[0]),
            "Documented prediction protocol changed")
    index=frozen_index()["splits"]["val"]
    first, cv=frozen_comparisons(index)
    sources=[("yolo_v1",first,"yolo","ap_predictions",THRESHOLDS),
             ("opencv_repaired",cv,"opencv","predictions",(None,))]
    if a.cached:
        cache=load_json(a.cached)
        require(cache["protocol"]==expected_protocol() and bool(cache["weights_sha256"]), "V2 cache protocol differs")
        same_validation(cache["images"],index)
        sources.append(("yolo_v2",cache["images"],"yolo","ap_predictions",THRESHOLDS))
    out=new_under_root(a.output)
    if a.run:
        sources.append(("yolo_v2",predict(run_path(a.run),out,index),"yolo","ap_predictions",THRESHOLDS))
    summarize_sweep(out,sources)
    print(f"Saved threshold table and per-GT coverage to {out}")


if __name__=="__main__":
    main()
