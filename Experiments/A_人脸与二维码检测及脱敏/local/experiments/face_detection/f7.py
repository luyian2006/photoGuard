"""F7 high recall. Only explicit Run/Resume evaluates full dev; never trains."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time
import traceback
import zipfile
import cv2
import numpy as np
import onnxruntime as ort
import f6
from io_support import read_json, write_json, training_lock, lock_is_held
from scrfd_detector import SCRFDDetector

BASE, ROOT, DEV, OLD, WEIGHT = f6.BASE, f6.ROOT, f6.DEV, f6.OLD, f6.WEIGHT
OUT = BASE / 'outputs/f7'
MODEL = OUT / 'model/scrfd_10g.onnx'
CFG = dict(seed=20261216, smoke_limit=12, scrfd_size=1280, scrfd_floor=.01,
           yunet_floor=.01, pairs=[[.65,.5],[.3,.1],[.05,.05],[.01,.01]],
           fusion='A score descending then B score descending; exact coordinate dedup only',
           scrfd_duplicate=dict(iou=.85, area_ratio=.85, center=.05),
           primary_pair=[.01,.01], objective='maximize Recall; no matched FP constraint')


def raw_a(d, image):
    h,w=image.shape[:2]
    pad=cv2.copyMakeBorder(image,0,(-h)%32,0,(-w)%32,cv2.BORDER_CONSTANT)
    raw=d.raw(pad);rows=[]
    for s in [8,16,32]:
        score=np.sqrt(np.clip(raw[f'cls_{s}'].reshape(-1),0,1)*np.clip(raw[f'obj_{s}'].reshape(-1),0,1))
        v=raw[f'bbox_{s}'].reshape(-1,4);yy,xx=np.mgrid[:pad.shape[0]//s,:pad.shape[1]//s]
        assert len(score)==len(xx.ravel())
        keep=score>=CFG['yunet_floor'];center=v[keep,:2]*s+np.c_[xx.ravel(),yy.ravel()][keep]*s
        wh=np.exp(v[keep,2:])*s;rows.extend(np.c_[center-wh/2,center+wh/2,score[keep]].tolist())
    return f6.array(rows)


def sample(rr):
    # Same frozen F6 stratification, fixed first 12 of its randomized 40 (no outcome selection).
    selected, groups = f6.sample(rr)
    rng = np.random.default_rng(CFG['seed'])
    ids = set(rng.choice(len(selected), CFG['smoke_limit'], replace=False).tolist())
    return [r for i,r in enumerate(selected) if i in ids], groups


def cache():
    frozen = read_json(BASE/'f5_v2/final_analysis/frozen_candidate.json')
    assert f6.sha(DEV) == frozen['manifest_sha256']
    assert f6.sha(WEIGHT) == frozen['model_sha256']
    rr, old = read_json(DEV), read_json(OLD/'metrics.json')
    assert len(rr) == 1187 and sum(not a['ignore'] for r in rr for a in r['annotations']) == 10748
    assert old['model_sha256'] == f6.sha(WEIGHT)
    assert old['protocol']['nms'] == .3 and old['protocol']['floor'] == .001
    per = read_json(OLD/'per_image.json')
    assert [r['id'] for r in rr] == [p['id'] for p in per]
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT/'baseline_history.json', dict(source=str(OLD), manifest_sha256=f6.sha(DEV),
               model_sha256=f6.sha(WEIGHT), metrics=old,
               note='Historical full dev counts reused. Missing coordinates obtained once, existing F6 compatible rows reused.'))
    return rr, {p['id']:p for p in per}


def identity(rr):
    paths = [Path(__file__), BASE/'scrfd_detector.py', BASE/'f6.py', BASE/'evaluation.py',
             BASE/'io_support.py', BASE/'run_baseline.py', BASE/'recall_first_analysis.py',
             DEV, WEIGHT, MODEL, MODEL.with_suffix('.source.json'), OLD/'metrics.json', OLD/'per_image.json']
    return dict(config=CFG, ids=[r['id'] for r in rr],
                versions=dict(ort=ort.__version__, cv2=cv2.__version__, numpy=np.__version__),
                hashes={str(p.relative_to(ROOT)):f6.sha(p) for p in paths})


def fuse(a, b):
    """Never compare cross-model raw scores. A prefix preserves A greedy matches.

    Only bit-identical rectangles are removed. No global IoU NMS or averaging.
    Ordinal scores encode a fixed source priority for the frozen score-sort matcher;
    they are NOT probabilities and may not be thresholded or used for AP.
    """
    rows, provenance, seen = [], [], {}
    for source, boxes in [('A',a),('B',b)]:
        boxes = f6.array(boxes)
        for p in boxes[np.argsort(-boxes[:,4], kind='stable')]:
            key = tuple(float(x) for x in p[:4])
            origin = dict(source=source, score=float(p[4]))
            if key in seen:
                provenance[seen[key]].append(origin)
            else:
                seen[key] = len(rows); rows.append(p.tolist()); provenance.append([origin])
    p = f6.array(rows)
    if len(p): p[:,4] = np.arange(len(p),0,-1,dtype=np.float32)/(len(p)+1)
    return p, provenance


def measure(r, boxes):
    p = f6.array(boxes); p = p[np.argsort(-p[:,4],kind='stable')]
    valid = [a for a in r['annotations'] if not a['ignore']]
    g = np.array([a['bbox_xyxy'] for a in valid],float).reshape(-1,4)
    matched, labels, _ = f6.MET['match'](g,[a['bbox_xyxy'] for a in r['annotations'] if a['ignore']],p)
    hit = matched >= 0
    small = np.array([np.prod(a['raw_bbox_xywh'][2:])<1024 for a in valid],bool)
    heavy = np.array([a['attributes']['occlusion']==2 for a in valid],bool)
    cov = np.array([f6.MET['coverage'](b,p) for b in g])
    counts = dict(tp=int(hit.sum()),fp=int((labels==2).sum()),gt=len(g),
                  small_tp=int((hit&small).sum()),small_gt=int(small.sum()),
                  heavy_tp=int((hit&heavy).sum()),heavy_gt=int(heavy.sum()),
                  coverage95=int((cov>=.95).sum()),coverage_full=int((cov>=1-1e-10).sum()),
                  coverage_sum=float(cov.sum()),all_gt_detected=int(hit.all()),candidates=len(p))
    return counts, hit, cov


def aggregate(rows, times):
    totals = {k:sum(r[k] for r in rows) for k in rows[0] if k!='candidates'}
    tp,fp,gt = (totals[k] for k in ['tp','fp','gt'])
    return dict(totals,recall=tp/gt,precision=tp/max(1,tp+fp),fn=gt-tp,
                small_recall=totals['small_tp']/max(1,totals['small_gt']),
                heavy_recall=totals['heavy_tp']/max(1,totals['heavy_gt']),
                gt_mean_coverage=totals['coverage_sum']/gt,coverage95_ratio=totals['coverage95']/gt,
                coverage_full_ratio=totals['coverage_full']/gt,
                image_all_gt_recall=totals['all_gt_detected']/len(rows),
                fp_per_image=fp/len(rows),candidate_total=sum(r['candidates'] for r in rows),
                candidate_p95=float(np.quantile([r['candidates'] for r in rows],.95)),
                mean_ms=float(np.mean(times)),p95_ms=float(np.quantile(times,.95)))


def summarize(db, folder, rr):
    configs = {}
    for ta,tb in CFG['pairs']:
        configs[f'A@{ta}']=('A',ta,None)
        configs[f'B@{tb}']=('B',None,tb)
        configs[f'C@A{ta}+B{tb}']=('C',ta,tb)
    data={k:[] for k in configs}; times={k:[] for k in configs}; complement={}
    # Bound full-dev memory: store one image of detailed provenance/GT audit at a
    # time, instead of retaining millions of Python dictionaries until json.dump.
    audit=sqlite3.connect(folder/'per_image_analysis.sqlite')
    audit.execute('pragma journal_mode=WAL')
    audit.execute('create table if not exists analysis(id text primary key,payload text)')
    for r in rr:
        payload=json.loads(db.execute('select payload from predictions where id=?',(r['id'],)).fetchone()[0])
        results={}; record=dict(id=r['id'],results={},pairs={})
        for key,(task,ta,tb) in configs.items():
            a=f6.array(payload['A']); b=f6.array(payload['B']); fusion_ms=0.
            if ta is not None:a=a[a[:,4]>=ta]
            if tb is not None:b=b[b[:,4]>=tb]
            if task=='C':
                start=time.perf_counter(); p, origins=fuse(a,b);fusion_ms=(time.perf_counter()-start)*1000
            else:p=a if task=='A' else b
            counts,hit,cov=measure(r,p);data[key].append(counts)
            times[key].append(payload['ms'][task] if task!='C' else payload['ms']['A']+payload['ms']['B']+fusion_ms)
            results[key]=hit
            record['results'][key]=dict(matched_gt=np.flatnonzero(hit).tolist(),coverage=cov.tolist(),counts=counts)
            if task=='C':record['results'][key]['candidate_provenance']=origins
        for ta,tb in CFG['pairs']:
            key=f'C@A{ta}+B{tb}';a,b,c=results[f'A@{ta}'],results[f'B@{tb}'],results[key]
            assert (c|~a).all(), 'Union must preserve baseline GT matches'
            v=dict(scrfd_only_gt=np.flatnonzero(b&~a).tolist(),fusion_gained_gt=np.flatnonzero(c&~a).tolist(),
                   fusion_lost_gt=np.flatnonzero(a&~c).tolist())
            record['pairs'][key]=v
            sums=complement.setdefault(key,dict(scrfd_only_gt=0,fusion_gained_gt=0,fusion_lost_gt=0))
            for k in sums:sums[k]+=len(v[k])
        audit.execute('insert or replace into analysis values(?,?)',(r['id'],json.dumps(record)))
        audit.commit()
    results={k:aggregate(data[k],times[k]) for k in configs}
    primary=f"C@A{CFG['primary_pair'][0]}+B{CFG['primary_pair'][1]}"
    audit.close()
    write_json(folder/'metrics.json',dict(images=len(rr),scope='FULL_DEV' if len(rr)==1187 else 'SMOKE_ONLY',
        results=results,complementarity=complement,primary=primary,target_recall=.9,
        target_reached=results[primary]['recall']>=.9,
        selection='Recall first; FP/image is cost only. Fixed pairs, no cross-model score equivalence; no fused AP.',
        timing='A/B end-to-end detector; C sum plus fusion; excludes image I/O and metrics. Reused A times are historical.'))


def reusable_a(r, floor=None):
    # Read-only compatible F6 coordinates; never touches F6 status/results.
    for scope in ['full','smoke']:
        folder=BASE/'outputs/f6'/scope
        if not (folder/'identity.json').exists() or not (folder/'predictions.sqlite').exists(): continue
        ident=read_json(folder/'identity.json')
        needed=[DEV,WEIGHT,BASE/'f6.py',BASE/'evaluation.py',BASE/'run_baseline.py']
        if any(ident['hashes'].get(str(p.relative_to(ROOT)))!=f6.sha(p) for p in needed):continue
        if ident['config']['floor']>(CFG['yunet_floor'] if floor is None else floor):continue
        with sqlite3.connect('file:'+str(folder/'predictions.sqlite')+'?mode=ro',uri=True) as db:
            row=db.execute('select payload from predictions where id=?',(r['id'],)).fetchone()
        if row:
            v=json.loads(row[0]);return f6.array(v['B']),v['ms']['B'],str(folder)
    return None


def run(smoke=False,resume=False,stop_after=None):
    allrows, history=cache();rr,groups=sample(allrows) if smoke else (allrows,{})
    if not MODEL.exists():raise FileNotFoundError(f'Official ONNX missing: {MODEL}. See docs/FACE_F7_HIGH_RECALL_PLAN.md; no downloads/retries performed.')
    receipt=read_json(MODEL.with_suffix('.source.json'))
    assert receipt['sha256']==f6.sha(MODEL),'Source receipt hash mismatch'
    folder=OUT/('smoke' if smoke else 'full');folder.mkdir(parents=True,exist_ok=True)
    ident=identity(rr)
    with training_lock(folder/'evaluation.lock'):
        if (folder/'identity.json').exists():assert read_json(folder/'identity.json')==ident,'Identity changed: refusing mixed Resume. Use separate versioned output after review.'
        else:write_json(folder/'identity.json',ident)
        if resume:
            if (folder/'STOP').exists():(folder/'STOP').unlink()
        elif (folder/'STOP').exists():raise RuntimeError('Stop pending; use Resume')
        write_json(folder/'sample.json',dict(seed=CFG['seed'],ids=ident['ids'],groups=groups))
        db=sqlite3.connect(folder/'predictions.sqlite');db.execute('pragma journal_mode=WAL');db.execute('create table if not exists predictions(id text primary key,payload text)')
        done={x[0] for x in db.execute('select id from predictions')};assert done<=set(ident['ids'])
        def status(state,**kw):write_json(folder/'status.json',dict(state=state,done=len(done),total=len(rr),pid=os.getpid(),time_ns=time.time_ns(),**kw))
        archives={}; detector_a=None; new=0
        try:
            status('RUNNING');cv2.setNumThreads(1)
            detector_b=SCRFDDetector(MODEL,CFG['scrfd_size'],CFG['scrfd_floor'])
            write_json(folder/'model_metadata.json',detector_b.metadata())
            for r in rr:
                if (folder/'STOP').exists():status('STOPPED');return
                if r['id'] in done:continue
                if r['archive'] not in archives:archives[r['archive']]=zipfile.ZipFile(ROOT/r['archive'])
                content=archives[r['archive']].read(r['member']);assert hashlib.sha256(content).hexdigest()==r['sha256']
                image=cv2.imdecode(np.frombuffer(content,np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION)
                assert image is not None and image.shape[:2]==(r['height'],r['width'])
                cached=reusable_a(r)
                if cached:a,ams,source=cached
                else:
                    if detector_a is None:detector_a=f6.ev.Detector(WEIGHT)
                    start=time.perf_counter();raw=raw_a(detector_a,image)
                    a=f6.nms(f6.clip(f6.nms(raw,.3),r['width'],r['height']),.3)
                    ams=(time.perf_counter()-start)*1000;source='F7 native original recompute, historical count regression'
                # Exact historical per-image TP/FP/candidate regression at all applicable A thresholds.
                for ta in sorted(set(p[0] for p in CFG['pairs'])):
                    m,_,_=measure(r,a[a[:,4]>=ta]);ref=next(v for v in history[r['id']]['curve'] if v['threshold']==ta)
                    assert (m['tp'],m['fp'],m['candidates'])==(ref['tp'],ref['fp'],ref['candidates']),'B_F4 regression'
                if (folder/'STOP').exists():status('STOPPED',uncommitted_id=r['id']);return
                start=time.perf_counter();b=detector_b.detect(image);bms=(time.perf_counter()-start)*1000
                for p in [a,b]:
                    assert np.isfinite(p).all() and (p[:,:2]>=0).all() and (p[:,[0,2]]<=r['width']).all() and (p[:,[1,3]]<=r['height']).all()
                payload=dict(A=a.tolist(),B=b.tolist(),ms=dict(A=ams,B=bms),a_source=source,size=[r['width'],r['height']])
                db.execute('insert into predictions values(?,?)',(r['id'],json.dumps(payload)));db.commit();done.add(r['id']);new+=1
                status('RUNNING',last_id=r['id']);print(f'{len(done)}/{len(rr)} SCRFD={bms:.1f}ms A={len(a)} B={len(b)}',flush=True)
                if stop_after and new>=stop_after:write_json(folder/'STOP',dict(test=True))
            if (folder/'STOP').exists():status('STOPPED');return
            status('ANALYZING');start=time.perf_counter();summarize(db,folder,rr)
            write_json(folder/'analysis_timing.json',dict(seconds=time.perf_counter()-start))
            write_json(folder/'complete.json',dict(identity=ident,images=len(rr)));status('COMPLETED')
        except BaseException:
            write_json(folder/f'failure.{time.time_ns()}.json',dict(traceback=traceback.format_exc()));status('FAILED');raise
        finally:
            db.close()
            for z in archives.values():z.close()


def main():
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['Run','Resume','Smoke','Status','Stop','Preflight','Cache','Estimate']);ap.add_argument('--smoke',action='store_true');ap.add_argument('--test-stop-after',type=int);args=ap.parse_args()
    smoke=args.smoke or args.action=='Smoke';folder=OUT/('smoke' if smoke else 'full')
    if args.action=='Cache':cache();return
    if args.action=='Estimate':
        sf=OUT/'smoke'
        if not (sf/'complete.json').exists():
            print('UNCALIBRATED: run 12-image Smoke after registering official weight. No SCRFD timing available.');return
        m=read_json(sf/'metrics.json');seconds=m['results'][m['primary']]['mean_ms']/1000
        analysis=read_json(sf/'analysis_timing.json')['seconds']/m['images']
        pure=1187*seconds/60;total=1187*(seconds+analysis)/60
        estimate=dict(inference_minutes=pure,inference_plus_analysis_minutes=total,
                      planning_minutes=[total*1.25,total*2+5],
                      note='12-image linear estimate, not a bound; I/O, dense candidate tail, CPU load vary.')
        write_json(OUT/'estimate.json',estimate);print(json.dumps(estimate,indent=2));return
    if args.action=='Preflight':
        rr,_=cache();state=dict(dev_images=len(rr),manifest_sha256=f6.sha(DEV),model_present=MODEL.exists(),model_path=str(MODEL),full_run_started=(OUT/'full/identity.json').exists())
        if MODEL.exists():
            state.update(model_sha256=f6.sha(MODEL),metadata=SCRFDDetector(MODEL,CFG['scrfd_size'],CFG['scrfd_floor']).metadata())
        write_json(OUT/'preflight.json',state);print(json.dumps(state,indent=2));return
    if args.action=='Status':
        s=read_json(folder/'status.json') if (folder/'status.json').exists() else dict(state='NOT_STARTED')
        held=lock_is_held(folder/'evaluation.lock') if folder.exists() else False
        s.update(lock_held=held,effective_state='INTERRUPTED' if s['state'] in ['RUNNING','ANALYZING'] and not held else s['state'])
        print(json.dumps(s,indent=2));return
    if args.action=='Stop':
        folder.mkdir(parents=True,exist_ok=True);write_json(folder/'STOP',dict(time_ns=time.time_ns()));print('Safe stop requested; finish current ORT call/image, Resume continues committed IDs.');return
    if args.test_stop_after and not smoke:ap.error('Test hook restricted to Smoke')
    run(smoke,args.action=='Resume',args.test_stop_after)


if __name__=='__main__':main()
