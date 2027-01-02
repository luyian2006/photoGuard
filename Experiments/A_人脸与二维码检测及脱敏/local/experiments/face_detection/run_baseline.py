"""Frozen production baseline. Run from any directory; resume JSONL predictions."""
import json, sys, hashlib, zipfile, time, platform, os
from pathlib import Path
from collections import Counter
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / 'results'
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT))
from algorithms.face_detector import detect_faces

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024), b''): h.update(b)
    return h.hexdigest()

def save(name, obj):
    p=OUT/name; t=p.with_suffix('.tmp')
    t.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8'); t.replace(p)

def records(split):
    return [json.loads(s) for s in (ROOT/f'datasets/processed/{split}.jsonl').read_text(encoding='utf-8').splitlines()]

def audit():
    result={}; sets={}
    with zipfile.ZipFile(ROOT/'docs/dataset_audit_evidence/wider_annotations.zip') as annzip:
        for split, expected in [('wider_train',12876),('wider_val',3226)]:
            rr=records(split); included=[r for r in rr if r['included']]
            assert len(included)==expected
            lines=annzip.read(f'wider_face_split/wider_face_{split[6:]}_bbx_gt.txt').decode().splitlines()
            raw={}; i=0
            while i<len(lines):
                name,n=lines[i],int(lines[i+1]); i+=2
                raw[name]=[list(map(float,s.split())) for s in lines[i:i+n]];i+=n
                if n==0 and i<len(lines) and not lines[i].endswith('.jpg'):
                    assert all(float(x)==0 for x in lines[i].split());i+=1
            assert len(raw)==len(rr)
            with zipfile.ZipFile(ROOT/rr[0]['archive']) as z:
                members=set(z.namelist())
                for r in rr:
                    assert r['member'] in members and r['ok']
                    assert raw[r['original_path']]==[a['raw_values'] for a in r['annotations']]
                    assert r['exif_orientation'] in (None,1)
                    for a in r['annotations']:
                        if a['attributes']['invalid']==1: assert a['ignore']
                assert len([n for n in members if n.lower().endswith('.jpg')])==len(rr)
            sets[split]={k:{r[k] for r in included} for k in ['sha256','pixel_sha256','group_id']}
            result[split]={'images':len(included),'valid_boxes':sum(not a['ignore'] for r in included for a in r['annotations']),
                'ignore_boxes':sum(a['ignore'] for r in included for a in r['annotations']), 'negative_images':sum(not r['annotations'] for r in included),
                'manifest_sha256':sha(ROOT/f'datasets/processed/{split}.jsonl'),'archive_sha256':sha(ROOT/rr[0]['archive'])}
    for k in sets['wider_train']: assert not sets['wider_train'][k]&sets['wider_val'][k]
    uf=records('ufdd')
    result['ufdd']={'images':len(uf),'gate':'BLOCKED: per-image license unresolved; no inference performed'}
    for s in sets:
        for k in sets[s]: assert not sets[s][k]&{r[k] for r in uf if r['included']}
    result['cross_split_hash_and_group_intersections']=0
    result['near_duplicates']='Existing complete pHash<=7 retrieval and visual decisions retained; unseen scene overlap cannot be excluded.'
    result['status']='PASS_WIDER; BLOCK_UFDD'
    save('data_audit.json',result)
    return result

def iou(box, boxes):
    boxes=np.asarray(boxes,dtype=float).reshape(-1,4)
    inter=np.maximum(0,np.minimum(box[2:],boxes[:,2:])-np.maximum(box[:2],boxes[:,:2])).prod(1)
    areas=np.maximum(0,boxes[:,2:]-boxes[:,:2]).prod(1)
    return inter/np.maximum(1e-12,areas+np.prod(np.maximum(0,np.array(box[2:])-box[:2]))-inter)

def match(preds, anns):
    valid=[a for a in anns if not a['ignore']]; ign=[a['bbox_xyxy'] for a in anns if a['ignore']]
    used=set(); outcomes=[]
    for p in sorted(preds,key=lambda p:-p['confidence']):
        overlaps=iou(p['bbox'],[a['bbox_xyxy'] for a in valid]); candidates=[j for j in range(len(valid)) if j not in used and overlaps[j]>=.5]
        if candidates:
            j=max(candidates,key=lambda j:overlaps[j]);used.add(j);outcomes.append((p['confidence'],1,0))
        elif len(overlaps) and overlaps.max()>=.5:
            outcomes.append((p['confidence'],0,1)) # duplicate detection, not ignored
        elif len(ign) and iou(p['bbox'],ign).max()>=.5: pass
        else: outcomes.append((p['confidence'],0,1))
    return valid,used,outcomes

def selftest():
    a=lambda b,ig=False:{'bbox_xyxy':b,'ignore':ig}
    p=lambda b,s=.9:{'bbox':b,'confidence':s}
    v,u,o=match([p([0,0,10,10]),p([0,0,10,10],.8),p([20,0,30,10])],[a([0,0,10,10]),a([20,0,30,10],True)])
    assert len(u)==1 and sum(x[2] for x in o)==1 and len(o)==2
    assert iou([0,0,10,10],[[0,0,20,10]])[0]==.5
    assert len(match([], [a([0,0,1,1])])[1])==0
    assert match([p([0,0,1,1])],[])[2][0][2]==1
    save('evaluator_tests.json',{'status':'PASS','checks':['one_to_one','duplicate_FP','ignore','IoU_boundary','negative','empty_prediction']})

def evaluate(rr, predictions):
    allout=[]; groups={}; per=[]
    for r in rr:
        p=predictions[r['id']]; valid,used,out=match(p['predictions'],r['annotations']); allout+=out
        for j,a in enumerate(valid):
            w,h=a['raw_bbox_xywh'][2:]; size=(w*h)**.5
            keys=['all','small' if size<32 else 'medium' if size<96 else 'large', 'size_lt10' if size<10 else 'size_10_32' if size<32 else 'size_ge32']
            keys += [f'{k}_{a["attributes"][k]:g}' for k in ['occlusion','illumination','blur']]
            if len(valid)>=20: keys+=['dense_ge20']
            for k in keys:
                groups.setdefault(k,[0,0]);groups[k][0]+=int(j in used);groups[k][1]+=1
        per.append({'id':r['id'],'tp':len(used),'fp':sum(x[2] for x in out),'fn':len(valid)-len(used)})
    allout.sort(key=lambda x:-x[0]); arr=np.array(allout); tp=np.cumsum(arr[:,1]); fp=np.cumsum(arr[:,2]); n=groups['all'][1]
    # Group equal scores before constructing PR, avoiding arbitrary tie ordering.
    idx=np.r_[np.flatnonzero(np.diff(arr[:,0])!=0),len(arr)-1]
    recall=tp[idx]/n; precision=tp[idx]/(tp[idx]+fp[idx]); rec=np.r_[0,recall,1]; pre=np.r_[0,precision,0]
    pre=np.maximum.accumulate(pre[::-1])[::-1]; ap=float(np.sum(np.diff(rec)*pre[1:]))
    P=float(tp[-1]/(tp[-1]+fp[-1])); R=float(tp[-1]/n)
    ms=[predictions[r['id']]['elapsed_ms'] for r in rr]
    metrics={'images':len(rr),'TP':int(tp[-1]),'FP':int(fp[-1]),'FN':n-int(tp[-1]),'precision':P,'recall':R,'f1':2*P*R/(P+R),'AP50_score_ge_0.8':ap,
      'AP50_full':None,'AP50_note':'Production threshold truncates predictions below 0.8. This is AP of frozen pipeline, not full-score model AP.',
      'recall_subsets':{k:{'tp':v[0],'gt':v[1],'recall':v[0]/v[1]} for k,v in groups.items()},'mean_ms':float(np.mean(ms)),'median_ms':float(np.median(ms))}
    save('baseline_metrics.json',metrics);save('per_image.json',per)
    np.savez(OUT/'pr_curve.npz',recall=recall,precision=precision,scores=arr[idx,0])
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.plot(recall,precision);plt.xlim(0,1);plt.ylim(0,1);plt.xlabel('Recall');plt.ylabel('Precision');plt.title('Frozen YuNet pipeline PR (scores >= 0.8)');plt.savefig(OUT/'baseline_pr.png');plt.close()
    keys=['small','medium','large'];plt.bar(keys,[metrics['recall_subsets'][k]['recall'] for k in keys]);plt.ylim(0,1);plt.ylabel('Recall');plt.savefig(OUT/'size_recall.png');plt.close()
    plt.hist(ms,bins=50);plt.xlabel('Production call latency (ms)');plt.ylabel('Images');plt.savefig(OUT/'latency.png');plt.close()
    print(json.dumps(metrics),flush=True)

def main():
    selftest(); audit(); rr=[r for r in records('wider_val') if r['included']]
    model=ROOT/'models/face_detection_yunet.onnx'
    config={'model_sha256':sha(model),'model_bytes':model.stat().st_size,'source_sha256':{n:sha(ROOT/n) for n in ['algorithms/face_detector.py','algorithms/regions.py']},
      'manifest_sha256':sha(ROOT/'datasets/processed/wider_val.jsonl'),'python':sys.version,'opencv':cv2.__version__,'numpy':np.__version__,'platform':platform.platform(),'opencv_threads':cv2.getNumThreads(),
      'score':.8,'nms':.3,'top_k':5000,'iou':.5,'ignore':'valid match first; duplicate valid FP; otherwise ignore IoU>=0.5 neutral; zero area ignore has no spatial extent',
      'timing':'perf_counter entire unchanged detect_faces incl model load, creation, detect and postprocess; excludes ZIP read/decode; 3 warmups excluded','small':'sqrt(raw_width*raw_height)<32', 'seed':0}
    if (OUT/'config.json').exists(): assert json.loads((OUT/'config.json').read_text())==config
    else: save('config.json',config)
    done={}; pfile=OUT/'predictions.jsonl'
    if pfile.exists():
        with pfile.open('rb+') as f:
            while True:
                pos=f.tell();line=f.readline()
                if not line:break
                try: p=json.loads(line)
                except json.JSONDecodeError:f.truncate(pos);break
                assert p['id'] not in done;done[p['id']]=p
    with zipfile.ZipFile(ROOT/rr[0]['archive']) as z, pfile.open('a',encoding='utf-8') as f:
        first=cv2.imdecode(np.frombuffer(z.read(rr[0]['member']),np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION)
        for _ in range(3):detect_faces(first,model)
        for i,r in enumerate(rr):
            if r['id'] in done:continue
            if (OUT.parent/'STOP').exists():print('STOP requested; predictions saved',flush=True);return
            data=z.read(r['member']);assert hashlib.sha256(data).hexdigest()==r['sha256']
            img=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION)
            assert img.shape[:2]==(r['height'],r['width'])
            t=time.perf_counter();pred=detect_faces(img,model);ms=(time.perf_counter()-t)*1000
            p={'id':r['id'],'predictions':pred,'elapsed_ms':ms};done[r['id']]=p
            f.write(json.dumps(p)+'\n');f.flush()
            if (i+1)%100==0:print(f'baseline {i+1}/{len(rr)}',flush=True)
    assert len(done)==len(rr);evaluate(rr,done)
    assert sha(model)==config['model_sha256']
    for n,h in config['source_sha256'].items():assert sha(ROOT/n)==h
    save('baseline_gate.json',{'status':'PASS_FROZEN_PIPELINE','images':len(rr),'full_score_AP':'not measured','production_unchanged':True})

if __name__=='__main__':main()
