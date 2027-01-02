"""Offline 9x9 F7 threshold analysis. Never runs a model."""
import csv
import json
import sqlite3
import time
from pathlib import Path
import cv2
import numpy as np
import f7

OUT=f7.BASE/'outputs/f7_threshold'
THRESHOLDS=[.01,.025,.05,.1,.2,.3,.4,.5,.65]
CACHE=f7.OUT/'smoke/predictions.sqlite'


def configs():
    return {**{f'A:{t}':dict(task='A',ta=t,tb=None) for t in THRESHOLDS},
            **{f'B:{t}':dict(task='B',ta=None,tb=t) for t in THRESHOLDS},
            **{f'C:{a}:{b}':dict(task='C',ta=a,tb=b) for a in THRESHOLDS for b in THRESHOLDS}}


def sort(a):
    a=f7.f6.array(a);return a[np.argsort(-a[:,4],kind='stable')]


def select(a,b,c):
    a=sort(a);b=sort(b)
    if c['ta'] is not None:a=a[a[:,4]>=c['ta']]
    if c['tb'] is not None:b=b[b[:,4]>=c['tb']]
    if c['task']=='A':return a
    if c['task']=='B':return b
    return f7.fuse(a,b)[0]


def scoremap(p,w,h):
    # Original-pixel box mask, same floor/ceil rectangle convention as production,
    # NO dilation. Highest score per pixel allows all nine thresholds without redrawing.
    m=np.zeros((h,w),np.float32)
    for box in sort(p)[::-1]:
        x1,y1=np.floor(box[:2]).astype(int);x2,y2=np.ceil(box[2:4]).astype(int)
        m[max(0,y1):min(h,y2),max(0,x1):min(w,x2)]=box[4]
    return m


def independent_match(r,p):
    """Direct scalar-per-prediction reference, independent of block/vector matcher."""
    gt=np.array([a['bbox_xyxy'] for a in r['annotations'] if not a['ignore']],np.float64).reshape(-1,4)
    ign=np.array([a['bbox_xyxy'] for a in r['annotations'] if a['ignore']],np.float64).reshape(-1,4)
    used=set();labels=[];assignment=[];ious=[]
    def overlap(box,boxes):
        inter=np.maximum(0,np.minimum(box[2:4],boxes[:,2:4])-np.maximum(box[:2],boxes[:,:2])).prod(1)
        return inter/np.maximum(1e-12,np.prod(box[2:4]-box[:2])+np.prod(boxes[:,2:4]-boxes[:,:2],axis=1)-inter)
    for box in np.asarray(p,np.float64).reshape(-1,5):
        ov=overlap(box,gt);candidates=[i for i in np.flatnonzero(ov>=.5) if i not in used]
        if candidates:
            j=max(candidates,key=lambda j:ov[j]);used.add(j);labels.append(1);assignment.append(j);ious.append(float(ov[j]))
        else:
            labels.append(2 if (ov>=.5).any() or not (overlap(box,ign)>=.5).any() else 0)
            assignment.append(-1);ious.append(None)
    return np.array(labels),np.array(assignment),ious


def measure(r,p,area=None,reference=False):
    start=time.perf_counter();p=sort(p)
    valid=[a for a in r['annotations'] if not a['ignore']]
    g=np.array([a['bbox_xyxy'] for a in valid],float).reshape(-1,4)
    matched,labels,which=f7.f6.MET['match'](g,[a['bbox_xyxy'] for a in r['annotations'] if a['ignore']],p)
    hit=matched>=0;match_ms=(time.perf_counter()-start)*1000
    if reference:
        rl,rw,_=independent_match(r,p)
        np.testing.assert_array_equal(rl,labels);np.testing.assert_array_equal(rw,which)
    start=time.perf_counter()
    cov=np.array([f7.f6.MET['coverage'](box,p) for box in g])
    if area is None:area=float((scoremap(p,r['width'],r['height'])>0).mean())
    small=np.array([np.prod(a['raw_bbox_xywh'][2:])<1024 for a in valid],bool)
    heavy=np.array([a['attributes']['occlusion']==2 for a in valid],bool)
    counts=dict(tp=int(hit.sum()),fp=int((labels==2).sum()),gt=len(g),
        small_tp=int((hit&small).sum()),small_gt=int(small.sum()),heavy_tp=int((hit&heavy).sum()),heavy_gt=int(heavy.sum()),
        coverage95=int((cov>=.95).sum()),coverage_full=int((cov>=1-1e-10).sum()),coverage_sum=float(cov.sum()),
        all_gt_detected=int(hit.all()),candidates=len(p),masked_fraction=area,pixels=r['width']*r['height'])
    return counts,dict(match_ms=match_ms,coverage_ms=(time.perf_counter()-start)*1000),dict(hit=hit,labels=labels,which=which,coverage=cov)


def aggregate(rows,times):
    cleaned=[{k:v for k,v in row.items() if k not in ['masked_fraction','pixels']} for row in rows]
    v=f7.aggregate(cleaned,times)
    fractions=np.array([r['masked_fraction'] for r in rows]);pixels=np.array([r['pixels'] for r in rows])
    return dict(v,masked_fraction_mean=float(fractions.mean()),masked_fraction_p95=float(np.quantile(fractions,.95)),
        masked_fraction_max=float(fractions.max()),masked_fraction_pixel_weighted=float(np.average(fractions,weights=pixels)))


def pareto(rows):
    return [r for r in rows if not any((q['tp']>=r['tp'] and q['fp']<=r['fp']) and
            (q['tp']>r['tp'] or q['fp']<r['fp']) for q in rows)]


def analyze():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'sensitivity.json').exists():raise FileExistsError('Existing threshold analysis; refusing overwrite')
    cv2.setNumThreads(1);rr,_=f7.sample(f7.read_json(f7.DEV));cc=configs()
    identity=f7.read_json(f7.OUT/'smoke/identity.json');assert identity==f7.identity(rr)
    data={k:[] for k in cc};times={k:[] for k in cc};elapsed=time.perf_counter()
    audit=sqlite3.connect(OUT/'sensitivity_per_image.sqlite');audit.execute('create table analysis(id text primary key,payload text)')
    with sqlite3.connect('file:'+str(CACHE)+'?mode=ro',uri=True) as db:
        for index,r in enumerate(rr):
            old=json.loads(db.execute('select payload from predictions where id=?',(r['id'],)).fetchone()[0])
            a,b=sort(old['A']),sort(old['B']);ma,mb=scoremap(a,r['width'],r['height']),scoremap(b,r['width'],r['height'])
            am={t:ma>=t for t in THRESHOLDS};bm={t:mb>=t for t in THRESHOLDS};record={}
            for key,c in cc.items():
                start=time.perf_counter();p=select(a,b,c);fusion_ms=(time.perf_counter()-start)*1000
                mask=am[c['ta']] if c['task']=='A' else bm[c['tb']] if c['task']=='B' else am[c['ta']]|bm[c['tb']]
                counts,timing,extra=measure(r,p,float(mask.mean()),reference=c['task']!='C' or key in ['C:0.01:0.01','C:0.65:0.5'])
                ms=old['ms']['A'] if c['task']=='A' else old['ms']['B'] if c['task']=='B' else old['ms']['A']+old['ms']['B']+fusion_ms
                data[key].append(counts);times[key].append(ms)
                record[key]=dict(counts=counts,timing=timing,fusion_ms=fusion_ms,matched_gt=np.flatnonzero(extra['hit']).tolist())
            audit.execute('insert into analysis values(?,?)',(r['id'],json.dumps(record)));audit.commit()
            print(f'Cache analysis {index+1}/12',flush=True)
    audit.close()
    rows=[dict(key=k,**cc[k],**aggregate(data[k],times[k])) for k in cc]
    fronts={task:pareto([r for r in rows if r['task']==task]) for task in ['A','B','C']}
    fronts['B_and_C']=pareto([r for r in rows if r['task'] in ['B','C']])
    def best(maxfn,tasks):
        candidates=[r for r in rows if r['task'] in tasks and r['fn']<=maxfn]
        return min(candidates,key=lambda r:(r['fp'],r['candidate_p95'],r['fn'],r['key'])) if candidates else None
    selected=dict(A_FN0=best(0,['B','C']),B_FN1=best(1,['B','C']),
                  C_REVIEW=best(2,['B','C']),C_FN0=best(0,['C']),C_FN1=best(1,['C']))
    result=dict(scope='12_IMAGE_THRESHOLD_SELECTION_ONLY',thresholds=THRESHOLDS,images=12,
        source_identity=identity,source_cache_sha256=f7.f6.sha(CACHE),results=rows,pareto=fronts,selected=selected,
        selection_rule='A min FP with FN<=0; B min FP with FN<=1; C min FP with FN<=2 (>=99% Recall on 226 GT). No F1/Precision selection.',
        seconds=time.perf_counter()-elapsed,no_model_inference=True)
    f7.write_json(OUT/'sensitivity.json',result)
    with (OUT/'sensitivity.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(json.dumps(selected,indent=2))


if __name__=='__main__':analyze()
