"""Inference-only E1/E2/E3 runner. Full runs require --run; --smoke uses 2 images."""
import argparse,hashlib,json,math,sqlite3,time,zipfile,sys,traceback,os
from pathlib import Path
import cv2,numpy as np,onnxruntime as ort
from run_baseline import ROOT,records,iou,sha
from io_support import write_json,read_json,training_lock,lock_is_held
B=Path(__file__).parent;OUT=B/'outputs/evaluation';OUT.mkdir(parents=True,exist_ok=True)
CFG={'floor':.01,'nms':.3,'iou':.5,'score':'sqrt(sigmoid(cls)*sigmoid(obj))','backend':'ONNX Runtime CPU FP32','threads':1,'controlled':640,'high':960,'tile_min':640,'overlap_min':.25,'max_tiles':6,'constraint':'precision>=.90 AND FP/image<=1; maximize recall, tie higher threshold','model_E3':'F2 fixed in advance; trained control, not chosen by new E1 outcomes'}
TASKS=[(f'A_{m}',m,'640') for m in ['original','F4','F2','F3']]+[(f'B_{m}',m,'native') for m in ['original','F4','F2','F3']]+[('M1','F2','960'),('M2','F2','tiles')]
def weights():return {m:OUT/'models'/f'{m}_dynamic.onnx' for m in ['original','F4','F2','F3']}
def identity():
    return {'config':CFG,'sources':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),B/'run_baseline.py',B/'io_support.py',ROOT/'datasets/processed/wider_val.jsonl',*weights().values()]}}
def letterbox(image,size):
    h,w=image.shape[:2];s=size/max(h,w);nw,nh=round(w*s),round(h*s);out=np.zeros((size,size,3),np.uint8);out[:nh,:nw]=cv2.resize(image,(nw,nh));return out,(nw/w,nh/h)
def windows(w,h):
    side=max(640,math.ceil(w/1.75),math.ceil(h/2.5));tw,th=min(w,side),min(h,side)
    nx=1 if w<=side else 2;ny=1 if h<=side else min(3,math.ceil((h-side)/(.75*side))+1)
    return [(int(x),int(y),int(x)+tw,int(y)+th) for y in np.linspace(0,h-th,ny).round() for x in np.linspace(0,w-tw,nx).round()]
def nms(boxes):
    a=np.asarray(boxes,np.float32).reshape(-1,5)
    if not len(a):return a
    wh=a[:,2:4]-a[:,:2];keep=(wh>0).all(1)&np.isfinite(a).all(1);a=a[keep];wh=wh[keep]
    if not len(a):return a
    inds=cv2.dnn.NMSBoxes(np.c_[a[:,:2],wh].tolist(),a[:,4].tolist(),0.,CFG['nms'],top_k=0)
    return a[np.asarray(inds,dtype=int).reshape(-1)]
class Detector:
    def __init__(self,path):
        opt=ort.SessionOptions();opt.intra_op_num_threads=1;opt.inter_op_num_threads=1;self.net=ort.InferenceSession(path.read_bytes(),sess_options=opt,providers=['CPUExecutionProvider'])
    def raw(self,image):
        names=[f'{head}_{s}' for head in ['cls','obj','bbox','kps'] for s in [8,16,32]]
        return dict(zip(names,self.net.run(names,{self.net.get_inputs()[0].name:cv2.dnn.blobFromImage(image)})))
    def detect(self,image):
        h,w=image.shape[:2];padded=cv2.copyMakeBorder(image,0,(-h)%32,0,(-w)%32,cv2.BORDER_CONSTANT,value=0);out=self.raw(padded);result=[];sites=0;retained=0
        for stride in [8,16,32]:
            score=np.sqrt(np.clip(out[f'cls_{stride}'].reshape(-1),0,1)*np.clip(out[f'obj_{stride}'].reshape(-1),0,1));bbox=out[f'bbox_{stride}'].reshape(-1,4);hh,ww=padded.shape[0]//stride,padded.shape[1]//stride;assert len(score)==hh*ww
            yy,xx=np.mgrid[:hh,:ww];grid=np.c_[xx.ravel(),yy.ravel()]*stride;keep=score>=CFG['floor'];sites+=len(score);retained+=int(keep.sum());v=bbox[keep];center=v[:,:2]*stride+grid[keep];wh=np.exp(v[:,2:])*stride;result.extend(np.c_[center-wh/2,center+wh/2,score[keep]].tolist())
        a=nms(result)
        if len(a):a[:,[0,2]]=a[:,[0,2]].clip(0,w);a[:,[1,3]]=a[:,[1,3]].clip(0,h);a=a[(a[:,2]>a[:,0])&(a[:,3]>a[:,1])]
        return a,sites,retained
    def predict(self,image,mode):
        h,w=image.shape[:2];views=list(dict.fromkeys([(0,0,w,h)]+(windows(w,h) if mode=='tiles' else [])));allboxes=[];sites=kept=0
        for x1,y1,x2,y2 in views:
            crop=image[y1:y2,x1:x2]
            if mode=='native':inp=crop;sx=sy=1.
            else:inp,(sx,sy)=letterbox(crop,960 if mode=='960' else 640)
            a,s,k=self.detect(inp);sites+=s;kept+=k
            if len(a):a[:,[0,2]]=a[:,[0,2]]/sx+x1;a[:,[1,3]]=a[:,[1,3]]/sy+y1;allboxes.extend(a.tolist())
        a=nms(allboxes)
        if len(a):a[:,[0,2]]=a[:,[0,2]].clip(0,w);a[:,[1,3]]=a[:,[1,3]].clip(0,h);a=a[(a[:,2]>a[:,0])&(a[:,3]>a[:,1])]
        return a,{'views':len(views),'raw_sites':sites,'above_floor_before_nms':kept}
def evaluate(rr,rows,folder):
    events=[];gt=smallgt=heavygt=0;per=[];group_counts={};matched=[]
    for r,row in zip(rr,rows):
        valid=[a for a in r['annotations'] if not a['ignore']];ignored=[a['bbox_xyxy'] for a in r['annotations'] if a['ignore']];used=set();out=[];gt+=len(valid)
        for a in valid:smallgt+=a['raw_bbox_xywh'][2]*a['raw_bbox_xywh'][3]<1024;heavygt+=a['attributes']['occlusion']==2
        for p in sorted(row['boxes'],key=lambda x:-x[4]):
            ov=iou(p[:4],[a['bbox_xyxy'] for a in valid]);cand=np.flatnonzero(ov>=.5);cand=[j for j in cand if j not in used]
            if cand:
                j=max(cand,key=lambda j:ov[j]);used.add(j);a=valid[j];out.append([p[4],1,0,int(a['raw_bbox_xywh'][2]*a['raw_bbox_xywh'][3]<1024),int(a['attributes']['occlusion']==2)]);matched.append((r['id'],j,p[4]))
            elif len(ov) and ov.max()>=.5:out.append([p[4],0,1,0,0])
            elif not len(ignored) or iou(p[:4],ignored).max()<.5:out.append([p[4],0,1,0,0])
        events.extend(out);per.append({'id':r['id'],'gt':len(valid),'small_gt':sum(a['raw_bbox_xywh'][2]*a['raw_bbox_xywh'][3]<1024 for a in valid),'events':out})
    a=np.asarray(events,float).reshape(-1,5);a=a[np.argsort(-a[:,0],kind='stable')]
    if len(a):
        c=np.cumsum(a[:,1:],axis=0);idx=np.r_[np.flatnonzero(np.diff(a[:,0])!=0),len(a)-1];tp,fp,st,ht=c[idx].T;scores=a[idx,0];precision=tp/(tp+fp);recall=tp/gt;ap=float(np.sum(np.diff(np.r_[0,recall])*np.maximum.accumulate(precision[::-1])[::-1]));feasible=np.flatnonzero((precision>=.9)&(fp/len(rr)<=1));j=int(feasible[np.argmax(recall[feasible])]) if len(feasible) else None
    else:scores=precision=recall=np.array([]);ap=0.;j=None
    selected=None if j is None else {'threshold':float(scores[j]),'precision':float(precision[j]),'recall':float(recall[j]),'f1':float(2*precision[j]*recall[j]/(precision[j]+recall[j])),'small_recall':float(st[j]/smallgt) if smallgt else None,'heavy_occlusion_recall':float(ht[j]/heavygt) if heavygt else None,'fp_per_image':float(fp[j]/len(rr)),'tp':int(tp[j]),'fp':int(fp[j])}
    threshold=selected['threshold'] if selected else math.inf;by_match={(i,j):s for i,j,s in matched}
    for r in rr:
        valid=[a for a in r['annotations'] if not a['ignore']];w,h=r['width'],r['height'];s=640/max(w,h);scale=math.sqrt(round(w*s)/w*round(h*s)/h)
        for j,a in enumerate(valid):
            size=math.sqrt(a['raw_bbox_xywh'][2]*a['raw_bbox_xywh'][3]);scaled=size*scale
            keys=['size_<10' if size<10 else 'size_10_32' if size<32 else 'size_32_96' if size<96 else 'size_96+',f'occlusion_{int(a["attributes"]["occlusion"])}','scaled_<8' if scaled<8 else 'scaled_8_16' if scaled<16 else 'scaled_16_32' if scaled<32 else 'scaled_32+','resolution_long>1536' if max(r['width'],r['height'])>1536 else 'resolution_long<=1536']
            for k in keys:
                v=group_counts.setdefault(k,[0,0]);v[1]+=1;v[0]+=int(by_match.get((r['id'],j),-1)>=threshold)
    result={'images':len(rr),'AP50_floor_0.01':ap,'selected':selected,'feasible':selected is not None,'mean_ms':float(np.mean([r['ms'] for r in rows])),'median_ms':float(np.median([r['ms'] for r in rows])),'groups':{k:{'tp':v[0],'gt':v[1],'recall':v[0]/v[1] if selected else None} for k,v in group_counts.items()},'GT':gt,'max_candidates':max(r['details']['above_floor_before_nms'] for r in rows),'max_views':max(r['details']['views'] for r in rows)}
    write_json(folder/'metrics.json',result);write_json(folder/'per_image.json',per);np.savez(folder/'pr.npz',scores=scores,precision=precision,recall=recall)
    return result
def smoke_records(manifest):
    indices=[0,len(manifest)//2,max(range(len(manifest)),key=lambda i:sum(not a['ignore'] and a['raw_bbox_xywh'][2]*a['raw_bbox_xywh'][3]<1024 for a in manifest[i]['annotations'])),max(range(len(manifest)),key=lambda i:manifest[i]['width']*manifest[i]['height'])]
    return [manifest[i] for i in dict.fromkeys(indices)]

def run(smoke=False):
    root=OUT/('smoke' if smoke else 'full');root.mkdir(exist_ok=True);ident=identity();manifest=[r for r in records('wider_val') if r['included']];rr=smoke_records(manifest) if smoke else manifest
    if not smoke:
        gate=read_json(OUT/'engineering_gate.json');assert gate['status']=='PASS' and gate['identity']==ident
    cv2.setNumThreads(1)
    with training_lock(OUT/'evaluation.lock'):
        db=sqlite3.connect(root/'predictions.sqlite',timeout=30);db.execute('PRAGMA journal_mode=WAL');db.execute('CREATE TABLE IF NOT EXISTS predictions(task TEXT,id TEXT,payload TEXT,PRIMARY KEY(task,id))')
        if (root/'identity.json').exists():assert read_json(root/'identity.json')==ident
        else:write_json(root/'identity.json',ident)
        try:
            for name,model,mode in TASKS:
                folder=root/name;folder.mkdir(exist_ok=True)
                if (folder/'complete.json').exists():
                    done=read_json(folder/'complete.json');assert done['identity']==ident and (folder/'metrics.json').exists();print('SKIP',name,flush=True);continue
                task_start=time.perf_counter()
                d=Detector(weights()[model]);cached={r[0] for r in db.execute('SELECT id FROM predictions WHERE task=?',(name,))}
                # Same warm-up for all backends; excludes decode and disk I/O from measured inference.
                d.predict(np.zeros((640,640,3),np.uint8),'640')
                with zipfile.ZipFile(ROOT/rr[0]['archive']) as z:
                    for i,r in enumerate(rr):
                        if r['id'] in cached:continue
                        if (OUT/'STOP').exists():write_json(root/'status.json',{'state':'STOPPED','task':name,'done':len(cached)});return
                        data=z.read(r['member']);assert hashlib.sha256(data).hexdigest()==r['sha256'];image=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION);t=time.perf_counter();boxes,details=d.predict(image,mode);ms=(time.perf_counter()-t)*1000
                        payload={'id':r['id'],'boxes':boxes.tolist(),'ms':ms,'details':details};db.execute('INSERT INTO predictions VALUES(?,?,?)',(name,r['id'],json.dumps(payload)));db.commit();cached.add(r['id']);write_json(root/'status.json',{'state':'RUNNING','task':name,'done':len(cached),'total':len(rr),'pid':os.getpid(),'time_ns':time.time_ns()},critical=False)
                        if (i+1)%100==0:print(name,i+1,flush=True)
                rows={r[0]:json.loads(r[1]) for r in db.execute('SELECT id,payload FROM predictions WHERE task=?',(name,))};assert set(rows)=={r['id'] for r in rr};evaluate(rr,[rows[r['id']] for r in rr],folder);write_json(folder/'complete.json',{'identity':ident,'images':len(rr),'last_attempt_wall_seconds':time.perf_counter()-task_start})
            summarize(root,rr,db);write_json(root/'status.json',{'state':'COMPLETED'})
        except BaseException:
            write_json(root/f'failure.{time.time_ns()}.json',{'reason':traceback.format_exc()});write_json(root/'status.json',{'state':'FAILED'});raise
        finally:db.close()
def summarize(root,rr,db):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    result={name:read_json(root/name/'metrics.json') for name,_,_ in TASKS};result['M0']=result['A_F2'];write_json(root/'summary.json',result)
    for prefix,names in [('controlled',['A_original','A_F4','A_F2','A_F3']),('application',['B_original','B_F4','B_F2','B_F3']),('multiscale',['A_F2','M1','M2'])]:
        plt.figure()
        for name in names:
            c=np.load(root/name/'pr.npz');plt.plot(c['recall'],c['precision'],label=name)
        plt.xlim(0,1);plt.ylim(0,1);plt.xlabel('Recall');plt.ylabel('Precision');plt.legend();plt.savefig(root/(prefix+'_pr.png'));plt.close()
        for chart,keys in [('sizes',['size_<10','size_10_32','size_32_96','size_96+']),('occlusion',['occlusion_0','occlusion_1','occlusion_2'])]:
            plt.figure();x=np.arange(len(keys))
            for k,name in enumerate(names):plt.bar(x+k*.8/len(names),[np.nan if result[name]['groups'].get(g,{}).get('recall') is None else result[name]['groups'][g]['recall'] for g in keys],.8/len(names),label=name)
            plt.xticks(x+.3,keys);plt.ylim(0,1);plt.ylabel('Recall (infeasible omitted)');plt.legend();plt.tight_layout();plt.savefig(root/(prefix+'_'+chart+'.png'));plt.close()
    plt.figure();names=['A_F2','M1','M2'];plt.bar(names,[result[n]['mean_ms'] for n in names]);plt.ylabel('Mean inference ms, CPU');plt.savefig(root/'multiscale_latency.png');plt.close()
    lines=['# Validation research results','All thresholds selected on WIDER Val; no independent generalization claim.','M0 reuses A_F2 exactly. Scores sqrt(cls*obj), floor=.01.','|Task|AP50 ≥.01|P|R|F1|Small R|Heavy R|FP/image|Mean ms|Median ms|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name,m in result.items():
        s=m['selected'];values=[s[k] for k in ['precision','recall','f1','small_recall','heavy_occlusion_recall','fp_per_image']] if s else [None]*6;lines.append('|'+name+'|'+ '|'.join('INFEASIBLE' if v is None else f'{v:.6f}' for v in [m['AP50_floor_0.01'],*values,m['mean_ms'],m['median_ms']])+'|')
    (root/'RESULTS.md').write_text('\n'.join(lines),encoding='utf-8')
    # Paired image bootstrap at the selected (fixed) thresholds, not new training seeds.
    comparisons={}
    for prefix in ['A','B']:
        for left,right in [('original','F4'),('F4','F2'),('F2','F3')]:
            names=[prefix+'_'+left,prefix+'_'+right];arrays=[]
            if not all(result[n]['feasible'] for n in names):comparisons[' vs '.join(names)]={'feasible':False};continue
            for name in names:
                threshold=result[name]['selected']['threshold'];per=read_json(root/name/'per_image.json');arrays.append(np.array([[sum(x[1] for x in r['events'] if x[0]>=threshold),sum(x[3] for x in r['events'] if x[0]>=threshold),r['gt'],r['small_gt']] for r in per]))
            diffs=[];rng=np.random.default_rng(20261210)
            for _ in range(500):
                ix=rng.integers(len(rr),size=len(rr));a,b=[x[ix].sum(0) for x in arrays];diffs.append([b[0]/max(b[2],1)-a[0]/max(a[2],1),b[1]/max(b[3],1)-a[1]/max(a[3],1)])
            comparisons[' vs '.join(names)]={'direction':'right minus left','recall_delta':result[names[1]]['selected']['recall']-result[names[0]]['selected']['recall'],'small_recall_delta':(result[names[1]]['selected']['small_recall'] or 0)-(result[names[0]]['selected']['small_recall'] or 0),'percentile95_CI_recall_small':np.quantile(diffs,[.025,.975],axis=0).T.tolist()}
    write_json(root/'paired_diagnosis.json',{'comparisons':comparisons,'resamples':500,'seed':20261210,'limits':'Paired images, fixed thresholds selected on same Val; not multi-seed training, not independent test, does not model event-level scene correlation or threshold-selection uncertainty.'})
    # Deterministic case selection: maximum FN and maximum TP at each selected threshold.
    with zipfile.ZipFile(ROOT/rr[0]['archive']) as z:
        for name,_,_ in TASKS:
            threshold=result[name]['selected']['threshold'] if result[name]['selected'] else math.inf;per=read_json(root/name/'per_image.json');rank=[]
            for r in per:
                tp=sum(e[1] for e in r['events'] if e[0]>=threshold);fp=sum(e[2] for e in r['events'] if e[0]>=threshold);rank.append((r['gt']-tp,tp,fp,r['id']))
            selected={'most_FN':max(rank),'most_TP':max(rank,key=lambda x:(x[1],x[3])),'most_FP':max(rank,key=lambda x:(x[2],x[3]))};write_json(root/name/'cases.json',selected)
            for kind,value in selected.items():
                r=next(r for r in rr if r['id']==value[3]);im=cv2.imdecode(np.frombuffer(z.read(r['member']),np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION);pred=json.loads(db.execute('SELECT payload FROM predictions WHERE task=? AND id=?',(name,r['id'])).fetchone()[0])
                for a in r['annotations']:
                    if not a['ignore']:b=list(map(int,a['bbox_xyxy']));cv2.rectangle(im,tuple(b[:2]),tuple(b[2:]),(0,180,0),1)
                for p in pred['boxes']:
                    if p[4]>=threshold:b=list(map(int,p[:4]));cv2.rectangle(im,tuple(b[:2]),tuple(b[2:]),(0,0,255),1)
                cv2.imencode('.jpg',im)[1].tofile(root/name/(kind+'.jpg'))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--run',action='store_true');ap.add_argument('--smoke',action='store_true');ap.add_argument('--status',action='store_true');ap.add_argument('--stop',action='store_true');ap.add_argument('--resume',action='store_true');args=ap.parse_args()
    if args.status:
        path=OUT/'full/status.json';state=read_json(path) if path.exists() else {'state':'NOT_STARTED'};held=lock_is_held(OUT/'evaluation.lock');state['process_lock_held']=held
        if state['state']=='RUNNING' and not held:state['effective_state']='INTERRUPTED'
        else:state['effective_state']=state['state']
        print(json.dumps(state,indent=2))
    elif args.stop:write_json(OUT/'STOP',{'requested_ns':time.time_ns()});print('Stop requested; exits after current image is committed.')
    else:
        if args.resume:
            if lock_is_held(OUT/'evaluation.lock'):raise RuntimeError('Evaluation already running')
            if (OUT/'STOP').exists():(OUT/'STOP').unlink()
        run(smoke=not args.run)
