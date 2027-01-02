"""Check a new QR gate against local cached regressions without replacing them."""
import argparse
from copy import deepcopy
import json
from pathlib import Path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True,help='Frozen ZVZ data directory')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--geometry',action='store_true',help='Also check new full-code anchors on all images')
    args=parser.parse_args()
    from algorithms.image_io import read_image
    from algorithms.qr_evidence import candidate_evidence
    from tools.qr_text_regression import OUTPUT,cases
    from tools.summarize_c_feedback import metrics
    from algorithms.qr_geometry import finder_anchors
    from algorithms.deduplication import merge_duplicate_regions
    groups={}
    lost=[]
    def check(name,path,old,gt,group):
        image=read_image(path)
        kept=[]
        for region in old:
            proposal=deepcopy(region)
            proposal['bbox']=proposal['coverage_compensation']['original_bbox']
            if candidate_evidence(image,proposal)['accepted']:
                kept.append(region)
        row={}
        for label,regions in [('before',old),('after',kept)]:
            row[label]=metrics(dict(gt=gt,regions=regions),'qr')
        if args.geometry:
            anchors=merge_duplicate_regions([dict(category='qr',bbox=b,confidence=None) for b in finder_anchors(image)])
            row['geometry']=metrics(dict(gt=gt,regions=anchors),'qr')
        groups.setdefault(group,[]).append(row)
        if row['after']['tp']<row['before']['tp']:
            lost.append(name)
        print(name,len(old),'->',len(kept),flush=True)
    for name,path,labels in cases():
        cached=OUTPUT/'after'/f'{name}.json'
        if not cached.exists():
            continue
        row=json.loads(cached.read_text(encoding='utf-8'))
        group=('text_with_qr' if name.startswith('text_with_') else 'text' if name.startswith('text_')
               or name in ('form','advertisement') else 'c_feedback' if name.startswith(('M','S')) else 'examples_unlabeled')
        check(name,path,row['regions'],row['gt'],group)
    index=json.loads((args.data/'index.json').read_text(encoding='utf-8'))['splits']['val']
    paths={Path(r['image']).stem:args.data/r['image'] for r in index}
    for cache in sorted((OUTPUT/'validation').glob('*.json')):
        row=json.loads(cache.read_text(encoding='utf-8'))
        check(row['name'],paths[row['name']],row['after'],row['gt'],'zvz_validation')
    result=dict(scope='Gate replay on previously accepted cached proposals; excludes new geometry and inference. IoU >= 0.30; development regression only.',lost_tp_cases=lost,groups={})
    if args.geometry:
        result['geometry_scope']='Separate new-anchor-only run on the same images; no new model inference. Unlabeled images have no accuracy interpretation.'
    for group,rows in groups.items():
        result['groups'][group]=dict(cases=len(rows))
        for label in (('before','after','geometry') if args.geometry else ('before','after')):
            result['groups'][group][label]={key:sum(r[label][key] for r in rows) for key in rows[0][label]}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
