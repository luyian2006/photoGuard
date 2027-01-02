"""Gate validation: all frozen validation QR images and 24 seeded negatives.

The same raw inference is reused before/after because only the final gate
changes. This is a validation subset, not a new independent test benchmark.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import random
from unittest.mock import patch


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--replay',action='store_true',help='Reapply final gate to cached inference without rerunning the model')
    args=parser.parse_args()
    from tools.low_cpu import limit_process
    limit_process()
    from algorithms.image_io import read_image
    from algorithms.qr_detector import detect_qr_codes
    from algorithms.qr_evidence import candidate_evidence
    from tools.qr_text_regression import OUTPUT
    data=args.data.resolve()
    index=json.loads((data/'index.json').read_text(encoding='utf-8'))['splits']['val']
    positive=[r for r in index if r['targets']]
    negative=random.Random(20261227).sample([r for r in index if not r['targets']],24)
    selected=positive+negative
    output=OUTPUT/'validation'
    output.mkdir(parents=True,exist_ok=True)
    for row in selected:
        path=data/row['image']
        target=output/(path.stem+'.json')
        if target.exists() and not args.replay:
            continue
        image=read_image(path)
        diagnostics={}
        if target.exists():
            before=json.loads(target.read_text(encoding='utf-8'))['before']
        else:
            with patch('algorithms.qr_detector.candidate_evidence',return_value=dict(accepted=True,reason='baseline_passthrough')):
                before=detect_qr_codes(image,diagnostics)
        after=[]
        audit=[]
        for region in before:
            proposal=deepcopy(region)
            proposal['bbox']=proposal['coverage_compensation']['original_bbox']
            evidence=candidate_evidence(image,proposal)
            audit.append(dict(bbox=proposal['bbox'],**evidence))
            if evidence['accepted']:
                kept=deepcopy(region)
                kept['qr_evidence']=evidence
                after.append(kept)
        record=dict(name=path.stem,id=row['id'],gt=[['qr',t['xyxy']] for t in row['targets']],
                    small_gt=[t['xyxy'] for t in row['targets'] if t['shortest_edge_px']<32],
                    before=before,after=after,audit=audit)
        target.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        print(path.stem,'GT',len(row['targets']),'QR',len(before),'->',len(after),flush=True)
    rows=[json.loads((output/(Path(r['image']).stem+'.json')).read_text(encoding='utf-8')) for r in selected]
    from tools.summarize_c_feedback import metrics
    summary=dict(cases=len(rows),positive_images=len(positive),negative_images=len(negative),seed=20261227,
                 scope='All QR-positive frozen validation images + 24 seeded negatives. Gate replay on identical merged inference; not an independent test set.')
    for version in ('before','after'):
        results=[metrics(dict(gt=r['gt'],regions=r[version]),'qr') for r in rows]
        small=[metrics(dict(gt=[['qr',b] for b in r['small_gt']],regions=r[version]),'qr') for r in rows if r['small_gt']]
        summary[version]={key:sum(v[key] for v in results) for key in results[0]}
        summary[version]['small_gt']=sum(v['gt'] for v in small)
        summary[version]['small_tp']=sum(v['tp'] for v in small)
    (OUTPUT/'validation_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':
    main()
