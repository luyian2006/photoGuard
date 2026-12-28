"""Compare a local challenge replay at IoU .50, including actual mask coverage."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from algorithms.masks import build_mask


def iou(a,b):
    inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return inter/max(1e-9,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)


def measure(case, regions):
    gt=case['gt']
    # Same greedy order as the supplied report: faces by confidence, QR in
    # detector order. A GT target can only be matched once.
    order=sorted(range(len(regions)),key=lambda i:-regions[i]['confidence']) if case['n'].startswith('F') else range(len(regions))
    used=set()
    matched=[]
    for index in order:
        options=[(iou(regions[index]['bbox'],box),j) for j,box in enumerate(gt) if j not in used]
        if options:
            score,j=max(options)
            if score>=.5:
                used.add(j)
                matched.append(j)
    regions=[dict(r,id=str(i)) for i,r in enumerate(regions)]
    shape=case['shape']
    mask=build_mask(shape,regions,[r['id'] for r in regions],expand=4)
    targets=[]
    for j,box in enumerate(gt):
        target=np.zeros(shape,np.uint8)
        if case['poly']:
            polygon=np.asarray(case['poly']).reshape(-1,4,2)[j]
            cv2.fillPoly(target,[np.rint(polygon).astype(np.int32)],255)
        else:
            x1,y1=np.floor(box[:2]).astype(int)
            x2,y2=np.ceil(box[2:]).astype(int)
            target[max(0,y1):min(shape[0],y2),max(0,x1):min(shape[1],x2)]=255
        pixels=target!=0
        coverage=float(np.count_nonzero(mask[pixels])/max(1,np.count_nonzero(pixels)))
        size=float(np.sqrt((box[2]-box[0])*(box[3]-box[1])))
        targets.append(dict(matched=j in used,size=size,coverage=coverage))
    return dict(gt=len(gt),predictions=len(regions),tp=len(matched),fp=len(regions)-len(matched),
                fn=len(gt)-len(matched),coverage95=sum(t['coverage']>=.95 for t in targets),
                coverage100=sum(t['coverage']==1 for t in targets),zero_coverage=sum(t['coverage']==0 for t in targets),targets=targets)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle',type=Path,required=True)
    parser.add_argument('--before',type=Path,required=True)
    parser.add_argument('--faces',type=Path,required=True)
    parser.add_argument('--qr',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    cases=json.loads((args.bundle/'cases.json').read_text(encoding='utf-8-sig'))
    result=dict(scope='30 selected feedback images used during development; not a new 1000-image evaluation.',
                method='Greedy IoU >= .50; EXIF-normalized pixels; build_mask expand=4. GT masks use rounded QR polygon vertices or floor/ceil face rectangles.',
                baseline_coordinate_mismatches=[],cases={},groups={},face_sizes={})
    rows=[]
    for case in cases:
        n=case['n']
        previous=json.loads((args.before/f'{n}.json').read_text(encoding='utf-8'))
        after_path=(args.faces if n.startswith('F') else args.qr)/f'{n}.json'
        after=json.loads(after_path.read_text(encoding='utf-8'))
        if [r['bbox'] for r in previous['regions']]!=case['boxes']:
            result['baseline_coordinate_mismatches'].append(n)
        row=dict(before=measure(case,previous['regions']),after=measure(case,after['regions']))
        group='faces' if n.startswith('F') else 'qr' if n.startswith('Q') else 'receipts'
        result['cases'][n]={v:{k:value for k,value in metrics.items() if k!='targets'} for v,metrics in row.items()}
        rows.append((group,row))
    for group in ('faces','qr','receipts'):
        selected=[r for g,r in rows if g==group]
        result['groups'][group]=dict(images=len(selected))
        for version in ('before','after'):
            result['groups'][group][version]={key:sum(r[version][key] for r in selected) for key in selected[0][version] if key!='targets'}
    for label,lo,hi in (('under16',0,16),('16to32',16,32),('32plus',32,float('inf'))):
        result['face_sizes'][label]={}
        for version in ('before','after'):
            selected=[t for group,row in rows if group=='faces' for t in row[version]['targets'] if lo<=t['size']<hi]
            result['face_sizes'][label][version]=dict(gt=len(selected),tp=sum(t['matched'] for t in selected),coverage95=sum(t['coverage']>=.95 for t in selected))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='cases'},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
