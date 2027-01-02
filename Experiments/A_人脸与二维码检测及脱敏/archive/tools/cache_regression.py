"""Local-only historical cache audit, capped at 3+3 forwards and 24 cached masks."""
import argparse,json,sqlite3,zipfile,hashlib,time
from pathlib import Path
import cv2,numpy as np
from algorithms.face_detector import detect_rows
from algorithms.qr_detector import detect_qr_codes,_load,NMS,structural_anchors
from algorithms.model_config import model_path
from algorithms.regions import clip_bbox
from algorithms.masks import build_mask
from algorithms.deduplication import merge_duplicate_regions
from algorithms import frozen_face as f
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--history',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args()
    root=args.history;F=root/'experiments/face_detection';Q=root/'experiments/qr_detection'
    manifest=json.loads((F/'f5_v2/dev.json').read_text(encoding='utf-8'))
    db=sqlite3.connect('file:'+str(F/'outputs/f7_threshold/full/predictions.sqlite')+'?mode=ro',uri=True)
    audit=[];coverage=[]
    for index,r in enumerate(manifest[:24]):
        p=json.loads(db.execute('select payload from predictions where id=?',(r['id'],)).fetchone()[0])
        aa,bb=f.array(p['A']),f.array(p['B']);ref,orig=f.fuse(aa[aa[:,4]>=.5],bb[bb[:,4]>=.3])
        if index<3:
            with zipfile.ZipFile(root/r['archive']) as z:content=z.read(r['member'])
            assert hashlib.sha256(content).hexdigest()==r['sha256']
            im=cv2.imdecode(np.frombuffer(content,np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION)
            start=time.perf_counter();actual,_=detect_rows(im);ms=(time.perf_counter()-start)*1000
            np.testing.assert_allclose(actual,ref,rtol=0,atol=1e-4)
            audit.append(dict(kind='face',sample=index,boxes=len(ref),max_abs_error=float(np.max(abs(actual-ref))) if len(ref) else 0.,ms=ms,status='PASS'))
        rs=[dict(id=f'F{i:03d}',category='face',bbox=clip_bbox(*p[:4],r['width'],r['height'])) for i,p in enumerate(ref)]
        gt=[a['bbox_xyxy'] for a in r['annotations'] if not a['ignore']]
        for expand in [0,4,8]:
            m=build_mask((r['height'],r['width'],3),rs,[v['id'] for v in rs],expand)
            vals=[]
            for b in gt:
                x1,y1,x2,y2=clip_bbox(*b,r['width'],r['height']);crop=m[y1:y2,x1:x2]
                if crop.size:vals.append(float(np.count_nonzero(crop)/crop.size))
            coverage.append(dict(sample=index,expand=expand,gt=len(vals),coverage_sum=sum(vals),coverage95=sum(v>=.95 for v in vals),coverage_full=sum(v==1 for v in vals),mask_pixels=int(np.count_nonzero(m)),image_pixels=m.size))
    db.close()
    cache=json.loads((Q/'v2/evaluations/zvz_v8n_hardneg_v2/predictions.json').read_text(encoding='utf-8'))
    rows=cache['images'];chosen=([r for r in rows if any(t['shortest_edge_px']<32 for t in r['targets'])][:1]+[r for r in rows if r['targets']][:1]+[r for r in rows if not r['targets']][:1])
    for index,r in enumerate(chosen):
        path=Q/'data/zvz_real_512_v1'/r['image'];im=cv2.imdecode(np.fromfile(path,np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION)
        ref=[v for v in r['methods']['yolo']['ap_predictions'] if v['score']>=.025]
        regions=detect_qr_codes(im)
        expected = merge_duplicate_regions([
            dict(category='qr', bbox=clip_bbox(*v['xyxy'],im.shape[1],im.shape[0]),
                 confidence=None, corners=[]) for v in ref],qr_structural_anchors=structural_anchors(im) if len(ref)>1 else [])
        assert [v['bbox'] for v in regions]==[v['bbox'] for v in expected]
        raw=_load(model_path('qr')).predict(source=im,**NMS,conf=.001,device='cpu',verbose=False,save=False)[0].boxes.data.detach().cpu().numpy()
        raw=raw[raw[:,4]>=.025]
        np.testing.assert_allclose(raw[:,:5],np.array([v['raw_xyxy']+[v['score']] for v in ref]).reshape(-1,5),rtol=0,atol=1e-3)
        audit.append(dict(kind='qr',sample=index,boxes=len(ref),status='PASS'))
    result=dict(inference_scope='3 face images; 3 QR images, twice each for internal raw/output parity; no full inference',regression=audit,
                coverage_scope='first 24 frozen dev images, cached boxes only; rasterized GT floor/ceil; not detection Recall',coverage=coverage)
    args.output.write_text(json.dumps(result,indent=2),encoding='utf-8');print('PASS',len(audit),'cached-image parity checks',flush=True)
if __name__=='__main__':main()
