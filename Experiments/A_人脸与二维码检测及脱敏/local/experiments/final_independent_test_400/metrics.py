"""Same confidence-ordered greedy one-to-one IoU matching as historical evaluators."""
import math
import numpy as np

def iou(box,boxes):
    a=np.asarray(boxes,float).reshape(-1,4);b=np.asarray(box,float)
    inter=np.maximum(0,np.minimum(b[2:],a[:,2:])-np.maximum(b[:2],a[:,:2])).prod(1)
    return inter/np.maximum(1e-12,np.maximum(0,a[:,2:]-a[:,:2]).prod(1)+np.maximum(0,b[2:]-b[:2]).prod()-inter)

def match(gt,predictions):
    used=set();matches=[];false_positive=[]
    # Public QR confidence is None: preserve public spatial order, never invent scores.
    order=sorted(range(len(predictions)),key=lambda i:-(predictions[i].get('confidence') or 0.))
    for i in order:
        p=predictions[i];ov=iou(p['bbox'],[g['bbox'] for g in gt])
        candidates=[j for j,v in enumerate(ov) if v>=.5 and j not in used and gt[j]['category']==p['category']]
        if candidates:
            j=max(candidates,key=lambda j:ov[j]);used.add(j);matches.append(dict(pred=i,gt=j,iou=float(ov[j])))
        else:false_positive.append(i)
    return dict(tp=len(matches),fp=len(false_positive),fn=len(gt)-len(matches),matches=matches,
        fp_indices=false_positive,fn_indices=[j for j in range(len(gt)) if j not in used])

def coverage(shape,gt,predictions):
    from algorithms.masks import build_mask,region_mask
    # Select every final candidate. This is an upper-bound automatic accept-all policy.
    mask=build_mask(shape,predictions,[p['id'] for p in predictions],expand=4)
    values=[]
    for g in gt:
        truth=region_mask(shape,dict(category=g['category'],bbox=g['bbox'],corners=g.get('polygon',[])))
        denominator=int(np.count_nonzero(truth))
        if not denominator: raise RuntimeError('Empty raster GT')
        numerator=int(np.count_nonzero((truth!=0)&(mask!=0)))
        values.append(dict(covered_pixels=numerator,gt_pixels=denominator,coverage=numerator/denominator))
    return values,mask

def divide(a,b): return a/b if b else None

def aggregate(records):
    n=len(records);tp=sum(r['tp'] for r in records);fp=sum(r['fp'] for r in records);fn=sum(r['fn'] for r in records)
    small=[(g,j in {m['gt'] for m in r['matches']}) for r in records for j,g in enumerate(r['gt']) if g['small']]
    positive=[r for r in records if r['gt']];negative=[r for r in records if not r['gt']]
    cover=[v['coverage'] for r in records for v in r['coverage']]
    times=[r['inference_seconds'] for r in records]
    return dict(images=n,targets=tp+fn,tp=tp,fp=fp,fn=fn,precision=divide(tp,tp+fp),recall=divide(tp,tp+fn),
        f1=divide(2*tp,2*tp+fp+fn),fp_per_image=divide(fp,n),small_targets=len(small),
        small_tp=sum(v for _,v in small),small_recall=divide(sum(v for _,v in small),len(small)),
        all_targets_detected_positive_images=sum(r['fn']==0 for r in positive),positive_images=len(positive),
        all_targets_detected_positive_ratio=divide(sum(r['fn']==0 for r in positive),len(positive)),
        all_targets_detected_all_images_ratio=divide(sum(r['fn']==0 for r in records),n),
        negative_images=len(negative),negative_images_with_fp=sum(r['fp']>0 for r in negative),
        negative_false_alarm_rate=divide(sum(r['fp']>0 for r in negative),len(negative)),
        mean_gt_coverage=float(np.mean(cover)) if cover else None,
        coverage_ge95_targets=sum(v>=.95 for v in cover),coverage_ge95_ratio=divide(sum(v>=.95 for v in cover),len(cover)),
        mean_inference_seconds=float(np.mean(times)) if times else None,
        median_inference_seconds=float(np.median(times)) if times else None,
        p95_inference_seconds=float(np.percentile(times,95)) if times else None)

def target_groups(records,field):
    keys=sorted({g[field] for r in records for g in r['gt']});out=[]
    for key in keys:
        gt=tp=0
        for r in records:
            hit={m['gt'] for m in r['matches']}
            for j,g in enumerate(r['gt']):
                if g[field]==key:gt+=1;tp+=j in hit
        out.append(dict(group=key,targets=gt,tp=tp,fn=gt-tp,recall=divide(tp,gt)))
    return out
