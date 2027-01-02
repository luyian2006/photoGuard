"""F6 inference only. Full dev requires explicit Run; Smoke is capped at 48 IDs."""
import argparse, ast, hashlib, json, math, os, sqlite3, sys, time, traceback, zipfile
from pathlib import Path
import cv2
import numpy as np
import evaluation as ev
from io_support import write_json, read_json, training_lock, lock_is_held
from run_baseline import ROOT, sha, iou

BASE = Path(__file__).resolve().parent
OUT = BASE / 'outputs/f6'
DEV = BASE / 'f5_v2/dev.json'
OLD = BASE / 'f5_v2/runs/F5_control_geometry/epoch_1/B_F4'
WEIGHT = ev.weights()['F4']
CFG = dict(seed=20261216, smoke_limit=40, floor=.05, thresholds=[.05,.1,.2,.3,.5,.65],
           tile_fraction=.625, scale=2., max_tile_long=1536, max_tile_pixels=1800000,
           nms_baseline=.3, nms_relaxed=.6, duplicate_iou=.65, duplicate_center=.2,
           duplicate_area_ratio=.5, backend='ORT CPU FP32, 1 thread')

def frozen_functions(path, names, namespace):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert len(nodes) == len(names)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),namespace)
    return namespace

# Reuse frozen geometry/matching functions without importing training dependencies.
MET = frozen_functions(BASE/'recall_first_analysis.py',
                       ['union_area','coverage','match','masks_coverage'], {'np':np,'cv2':cv2})

def array(a): return np.asarray(a, np.float32).reshape(-1,5)

def nms(a, threshold):
    a = array(a)
    a = a[np.isfinite(a).all(1) & ((a[:,2:4]-a[:,:2])>0).all(1)]
    if not len(a): return a
    ids = cv2.dnn.NMSBoxes(np.c_[a[:,:2],a[:,2:4]-a[:,:2]].tolist(),a[:,4].tolist(),0.,threshold,top_k=0)
    return a[np.asarray(ids,int).reshape(-1)]

def clip(a,w,h):
    a=array(a).copy(); a[:,[0,2]]=a[:,[0,2]].clip(0,w); a[:,[1,3]]=a[:,[1,3]].clip(0,h)
    return a[((a[:,2:4]-a[:,:2])>0).all(1)]

def raw_boxes(d,im):
    h,w=im.shape[:2]; pad=cv2.copyMakeBorder(im,0,(-h)%32,0,(-w)%32,cv2.BORDER_CONSTANT)
    raw=d.raw(pad); rows=[]
    for s in [8,16,32]:
        score=np.sqrt(np.clip(raw[f'cls_{s}'].reshape(-1),0,1)*np.clip(raw[f'obj_{s}'].reshape(-1),0,1))
        v=raw[f'bbox_{s}'].reshape(-1,4); yy,xx=np.mgrid[:pad.shape[0]//s,:pad.shape[1]//s]
        assert len(score)==len(xx.ravel())
        keep=score>=CFG['floor']; center=v[keep,:2]*s+np.c_[xx.ravel(),yy.ravel()][keep]*s
        wh=np.exp(v[keep,2:])*s; rows.extend(np.c_[center-wh/2,center+wh/2,score[keep]].tolist())
    return array(rows)

def windows(w,h):
    tw,th=math.ceil(w*CFG['tile_fraction']),math.ceil(h*CFG['tile_fraction'])
    return list(dict.fromkeys((x,y,x+tw,y+th) for y in [0,h-th] for x in [0,w-tw]))

def tile_shape(w,h):
    s=min(CFG['scale'],CFG['max_tile_long']/max(w,h),math.sqrt(CFG['max_tile_pixels']/(w*h)))
    nw,nh=max(1,math.floor(w*s)),max(1,math.floor(h*s))
    return nw,nh,nw/w,nh/h

def map_back(a,window,sx,sy,w,h):
    a=array(a).copy(); x,y,_,_=window
    a[:,[0,2]]=a[:,[0,2]]/sx+x; a[:,[1,3]]=a[:,[1,3]]/sy+y
    return clip(a,w,h)

def fuse(a):
    # No box averaging: only near-identical boxes are suppressed. Score-stable order.
    a=array(a); a=a[np.argsort(-a[:,4],kind='stable')]; keep=[]
    for p in a:
        if keep:
            b=array(keep); wh=b[:,2:4]-b[:,:2]; pw=p[2:4]-p[:2]
            ratio=np.minimum(wh.prod(1),pw.prod())/np.maximum(wh.prod(1),pw.prod())
            center=np.abs((b[:,:2]+b[:,2:4]-p[:2]-p[2:4])/2)
            same=(iou(p[:4],b[:,:4])>=CFG['duplicate_iou']) & (ratio>=CFG['duplicate_area_ratio']) & (center<=CFG['duplicate_center']*np.minimum(wh,pw)).all(1)
            if same.any(): continue
        keep.append(p)
    return array(keep)

def sample(rr):
    rng=np.random.default_rng(CFG['seed']); selected=[]; groups={}
    valid=lambda r:[a for a in r['annotations'] if not a['ignore']]
    tests={'ordinary':lambda r:0<len(valid(r))<20,'small':lambda r:any(np.prod(a['raw_bbox_xywh'][2:])<1024 for a in valid(r)),
           'heavy':lambda r:any(a['attributes']['occlusion']==2 for a in valid(r)),
           'dense':lambda r:len(valid(r))>=20,'negative':lambda r:not valid(r)}
    for name,test in tests.items():
        pool=[i for i,r in enumerate(rr) if test(r)]; groups[name]=len(pool)
        avail=[i for i in pool if i not in selected]
        selected.extend(rng.choice(avail,min(8,len(avail)),replace=False).tolist())
    rest=[i for i in range(len(rr)) if i not in selected]
    selected.extend(rng.choice(rest,CFG['smoke_limit']-len(selected),replace=False).tolist())
    return [rr[i] for i in sorted(selected)],groups

def identity(rr):
    paths=[Path(__file__),BASE/'evaluation.py',BASE/'run_baseline.py',BASE/'io_support.py',BASE/'recall_first_analysis.py',DEV,WEIGHT,OLD/'metrics.json',OLD/'per_image.json']
    return dict(config=CFG,ids=[r['id'] for r in rr],hashes={str(p.relative_to(ROOT)):sha(p) for p in paths})

def cache_analysis():
    m=read_json(OLD/'metrics.json'); per=read_json(OLD/'per_image.json'); rr=read_json(DEV)
    frozen=read_json(BASE/'f5_v2/final_analysis/frozen_candidate.json')
    assert len(rr)==1187 and [r['id'] for r in rr]==[p['id'] for p in per]
    assert sha(DEV)==frozen['manifest_sha256'] and sha(WEIGHT)==frozen['model_sha256']==m['model_sha256']
    assert m['protocol']['nms']==.3 and m['protocol']['floor']==.001
    curves=[]
    for j,v in enumerate(m['curve']):
        assert v['tp']==sum(p['curve'][j]['tp'] for p in per) and v['fp']==sum(p['curve'][j]['fp'] for p in per)
        p=v['tp']/max(1,v['tp']+v['fp']); r=v['recall']
        curves.append(dict(v,precision=p,f1=2*p*r/max(1e-12,p+r),fn=v['gt']-v['tp'],
                           candidate_median=v['candidate_quantiles'][1],candidate_p95=v['candidate_quantiles'][2]))
    result=dict(images=1187,curves=curves,AP50_floor001=m['AP50_floor_001'],
                baseline=next(v for v in curves if v['threshold']==.65),
                budgets={str(b):max((v for v in curves if v['fp_per_image']<=b),key=lambda v:(v['recall'],-v['fp']),default=None) for b in [1,3,5]},
                unavailable=['box_union_coverage','mask_coverage','mean_ms'],median_ms=m['median_ms'],p95_ms=m['p95_ms'],
                note='Existing counts reused. No internal-dev box coordinates or complete latency vector exist in historical cache; manual Run obtains missing data once. Val caches contain different IDs and cannot substitute.')
    OUT.mkdir(parents=True,exist_ok=True); write_json(OUT/'baseline_cache_analysis.json',result)
    return result

def per_metrics(r,boxes,thresholds=None):
    p=array(boxes);p=p[np.argsort(-p[:,4],kind='stable')]
    valid=[a for a in r['annotations'] if not a['ignore']]; g=np.asarray([a['bbox_xyxy'] for a in valid],float).reshape(-1,4)
    matched,labels,_=MET['match'](g,[a['bbox_xyxy'] for a in r['annotations'] if a['ignore']],p)
    small=np.array([np.prod(a['raw_bbox_xywh'][2:])<1024 for a in valid],bool)
    heavy=np.array([a['attributes']['occlusion']==2 for a in valid],bool); curve=[]
    for t in thresholds or CFG['thresholds']:
        q=p[p[:,4]>=t];hit=matched>=t
        cov=np.array([MET['coverage'](b,q) for b in g]); mask=MET['masks_coverage'](g,q,r['width'],r['height']) if len(g) else np.array([])
        curve.append(dict(threshold=t,tp=int(hit.sum()),fp=int(((labels==2)&(p[:,4]>=t)).sum()),gt=len(g),small_gt=int(small.sum()),heavy_gt=int(heavy.sum()),small_tp=int((hit&small).sum()),heavy_tp=int((hit&heavy).sum()),candidates=len(q),coverage95=int((cov>=.95).sum()),coverage_full=int((cov>=1-1e-10).sum()),mask4_coverage95=int((mask>=.95).sum()),mask4_coverage_full=int((mask>=1-1e-10).sum())))
    active=labels!=0
    return dict(curve=curve,events=np.c_[p[active,4],labels[active]==1,labels[active]==2].tolist())

def aggregate(per,times,thresholds=None):
    curve=[]
    for j,t in enumerate(thresholds or CFG['thresholds']):
        mm=[m['curve'][j] for m in per]; sums={k:sum(v[k] for v in mm) for k in mm[0] if k not in ['threshold','candidates']};tp,fp,gt=[sums[k] for k in ['tp','fp','gt']]
        p=tp/max(1,tp+fp);r=tp/max(1,gt)
        curve.append(dict(sums,threshold=t,recall=r,precision=p,f1=2*p*r/max(1e-12,p+r),fn=gt-tp,fp_per_image=fp/len(mm),small_recall=sums['small_tp']/max(1,sums['small_gt']),heavy_recall=sums['heavy_tp']/max(1,sums['heavy_gt']),candidate_median=float(np.median([v['candidates'] for v in mm])),candidate_p95=float(np.quantile([v['candidates'] for v in mm],.95)),**{k+'_ratio':sums[k]/max(1,gt) for k in ['coverage95','coverage_full','mask4_coverage95','mask4_coverage_full']}))
    events=np.asarray([e for m in per for e in m['events']]).reshape(-1,3);ap=0.
    if len(events):
        events=events[np.argsort(-events[:,0],kind='stable')];c=np.cumsum(events[:,1:],axis=0);idx=np.r_[np.flatnonzero(np.diff(events[:,0])!=0),len(events)-1];tp,fp=c[idx].T;pr=tp/np.maximum(1,tp+fp);re=tp/max(1,curve[0]['gt']);ap=float(np.sum(np.diff(np.r_[0,re])*np.maximum.accumulate(pr[::-1])[::-1]))
    return dict(curve=curve,AP50_floor005=ap,AP_truncated=True,mean_ms=float(np.mean(times)),p95_ms=float(np.quantile(times,.95)),budgets={str(b):max((v for v in curve if v['fp_per_image']<=b),key=lambda v:(v['recall'],-v['fp']),default=None) for b in [1,3,5]})

def summarize(db,folder,rr):
    result={}; tasks=['B','NMS_control','C']; data={t:[] for t in tasks}; times={t:[] for t in tasks}
    for r in rr:
        row=json.loads(db.execute('select payload from predictions where id=?',(r['id'],)).fetchone()[0])
        for t in tasks:
            data[t].append(per_metrics(r,row[t]));times[t].append(row['ms'][t])
    for t in tasks: result[t]=aggregate(data[t],times[t])
    def select_threshold(task,budget):
        events=np.asarray([e for m in data[task] for e in m['events']]).reshape(-1,3)
        if not len(events):return 1.000001
        events=events[np.argsort(-events[:,0],kind='stable')];c=np.cumsum(events[:,1:],axis=0)
        ix=np.r_[np.flatnonzero(np.diff(events[:,0])!=0),len(events)-1]
        feasible=ix[c[ix,1]<=budget*len(rr)+1e-9]
        if not len(feasible):return 1.000001
        # Max TP, then minimum FP; stable high-score tie.
        best=max(feasible,key=lambda i:(c[i,0],-c[i,1],events[i,0]))
        return float(events[best,0])
    burden_targets={str(b):b for b in [1,3,5]}
    burden_targets.update({'B@'+str(v['threshold']):v['fp_per_image'] for v in result['B']['curve']})
    requested={t:{k:select_threshold(t,b) for k,b in burden_targets.items()} for t in tasks}
    exact={}
    for task in tasks:
        thresholds=sorted(set(requested[task].values())); rows=[]
        for r in rr:
            row=json.loads(db.execute('select payload from predictions where id=?',(r['id'],)).fetchone()[0])
            rows.append(per_metrics(r,row[task],thresholds))
        summarized=aggregate(rows,times[task],thresholds)['curve']; by={v['threshold']:v for v in summarized}
        exact[task]={k:by[t] for k,t in requested[task].items()}
    write_json(folder/'matched_burden.json',dict(targets=burden_targets,results=exact,
               rule='Exact observed score knots, max TP under FP budget, tie fewer FP/higher threshold. No inference or parameter search. Compare actual FP/image and candidate P95; thresholds selected on same dev.'))
    if len(rr)==1187:
        old=cache_analysis()
        for v in result['B']['curve']:
            ref=next(x for x in old['curves'] if x['threshold']==v['threshold'])
            assert (v['tp'],v['fp'])==(ref['tp'],ref['fp']),'Baseline protocol regression'
    write_json(folder/'metrics.json',dict(images=len(rr),scope='FULL_DEV' if len(rr)==1187 else 'SMOKE_ONLY_NO_EXTRAPOLATION',results=result,
               comparisons=dict(same_threshold='B versus C at every curve row; NMS_control isolates relaxed original NMS',matched_burden='budgets 1/3/5 select max Recall on fixed grid; inspect actual FP/image gap, not exact equivalence'),
               latency_note='Native and relaxed NMS cost separately measured; C includes native forward + relaxed original NMS + all tiles + fusion; excludes decode, disk and metric calculation. B/NMS_control share forward. Mask expansion never affects detection Recall.'))

def run(smoke=False,resume=False,stop_after=None):
    cache_analysis(); allrows=read_json(DEV); assert len(allrows)==1187
    rr,groups=sample(allrows) if smoke else (allrows,{})
    folder=OUT/('smoke' if smoke else 'full');folder.mkdir(parents=True,exist_ok=True)
    ident=identity(rr)
    with training_lock(folder/'evaluation.lock'):
        if resume:
            if (folder/'STOP').exists(): (folder/'STOP').unlink()
        elif (folder/'STOP').exists():raise RuntimeError('Stop pending: use Resume')
        if (folder/'identity.json').exists():assert read_json(folder/'identity.json')==ident,'Identity changed; refusing mixed cache'
        else:write_json(folder/'identity.json',ident)
        write_json(folder/'sample.json',dict(seed=CFG['seed'],ids=ident['ids'],population_groups=groups))
        db=sqlite3.connect(folder/'predictions.sqlite');db.execute('pragma journal_mode=WAL');db.execute('create table if not exists predictions(id text primary key,payload text)')
        done={r[0] for r in db.execute('select id from predictions')};assert done<=set(ident['ids'])
        def status(state,**kw): write_json(folder/'status.json',dict(state=state,done=len(done),total=len(rr),pid=os.getpid(),time_ns=time.time_ns(),**kw))
        archives={}; completed=0
        try:
            status('RUNNING');cv2.setNumThreads(1); d=ev.Detector(WEIGHT);d.raw(np.zeros((64,96,3),np.uint8))
            for r in rr:
                if (folder/'STOP').exists():status('STOPPED');return
                if r['id'] in done:continue
                if r['archive'] not in archives:archives[r['archive']]=zipfile.ZipFile(ROOT/r['archive'])
                content=archives[r['archive']].read(r['member']);assert hashlib.sha256(content).hexdigest()==r['sha256']
                im=cv2.imdecode(np.frombuffer(content,np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION)
                assert im is not None and im.shape[:2]==(r['height'],r['width'])
                h,w=im.shape[:2];start=time.perf_counter();raw=raw_boxes(d,im);forward=(time.perf_counter()-start)*1000
                start=time.perf_counter(); b=nms(clip(nms(raw,.3),w,h),.3);bms=forward+(time.perf_counter()-start)*1000
                start=time.perf_counter(); control=nms(clip(nms(raw,.6),w,h),.6);nmsms=(time.perf_counter()-start)*1000
                local=[];details=[];start=time.perf_counter()
                for window in windows(w,h):
                    if (folder/'STOP').exists():status('STOPPED',uncommitted_id=r['id']);return
                    x,y,x2,y2=window;nw,nh,sx,sy=tile_shape(x2-x,y2-y)
                    tile=cv2.resize(im[y:y2,x:x2],(nw,nh));a=nms(clip(nms(raw_boxes(d,tile),.6),nw,nh),.6)
                    a=map_back(a,window,sx,sy,w,h);local.extend(a.tolist());details.append(dict(window=window,input=[nw,nh],scale=[sx,sy],candidates=len(a)))
                c=fuse(np.concatenate([control,array(local)]));cms=forward+nmsms+(time.perf_counter()-start)*1000
                import ctypes
                class PM(ctypes.Structure):
                    _fields_=[('cb',ctypes.c_ulong),('PageFaultCount',ctypes.c_ulong)]+[(k,ctypes.c_size_t) for k in ['PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage']]
                kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.GetCurrentProcess.restype=ctypes.c_void_p
                psapi=ctypes.WinDLL('psapi',use_last_error=True);psapi.GetProcessMemoryInfo.argtypes=[ctypes.c_void_p,ctypes.POINTER(PM),ctypes.c_ulong]
                mem=PM();mem.cb=ctypes.sizeof(mem)
                if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(),ctypes.byref(mem),mem.cb):raise ctypes.WinError(ctypes.get_last_error())
                payload=dict(B=b.tolist(),NMS_control=control.tolist(),C=c.tolist(),ms=dict(B=bms,NMS_control=forward+nmsms,C=cms),windows=details,size=[w,h],rss_bytes=mem.WorkingSetSize,peak_rss_bytes=mem.PeakWorkingSetSize)
                db.execute('insert into predictions values(?,?)',(r['id'],json.dumps(payload)));db.commit();done.add(r['id']);completed+=1;status('RUNNING',last_id=r['id']);print(f'{len(done)}/{len(rr)} C={cms:.1f}ms',flush=True)
                if stop_after and completed>=stop_after:write_json(folder/'STOP',dict(test=True))
            if (folder/'STOP').exists():status('STOPPED');return
            status('ANALYZING');summarize(db,folder,rr);write_json(folder/'complete.json',dict(identity=ident,images=len(rr)));status('COMPLETED')
        except BaseException:
            write_json(folder/f'failure.{time.time_ns()}.json',dict(traceback=traceback.format_exc()));status('FAILED');raise
        finally:
            db.close()
            for z in archives.values():z.close()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['Run','Smoke','Status','Stop','Resume','Cache']);ap.add_argument('--smoke',action='store_true');ap.add_argument('--test-stop-after',type=int);args=ap.parse_args()
    folder=OUT/('smoke' if args.smoke or args.action=='Smoke' else 'full')
    if args.action=='Cache':cache_analysis();return
    if args.action=='Status':
        s=read_json(folder/'status.json') if (folder/'status.json').exists() else dict(state='NOT_STARTED')
        held=lock_is_held(folder/'evaluation.lock') if folder.exists() else False
        s['lock_held']=held;s['effective_state']='INTERRUPTED' if s['state'] in ['RUNNING','ANALYZING'] and not held else s['state'];print(json.dumps(s,indent=2));return
    if args.action=='Stop':folder.mkdir(parents=True,exist_ok=True);write_json(folder/'STOP',dict(request_ns=time.time_ns()));print('Safe stop requested; resumes from last committed image.');return
    if args.test_stop_after and not (args.smoke or args.action=='Smoke'):ap.error('Test stop hook restricted to Smoke')
    run(args.smoke or args.action=='Smoke',args.action=='Resume',args.test_stop_after)

if __name__=='__main__':main()
