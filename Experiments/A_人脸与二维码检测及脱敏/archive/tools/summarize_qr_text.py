"""Summarize completed local QR text regression without exporting input photos."""
from copy import deepcopy
import json


def main():
    from tools.low_cpu import limit_process
    limit_process()
    from algorithms.image_io import read_image
    from algorithms.qr_evidence import candidate_evidence
    from tools.qr_text_regression import OUTPUT,cases
    from tools.summarize_c_feedback import metrics
    names=[n for n,_,_ in cases()]+['low_contrast']
    before={n:json.loads((OUTPUT/'before'/f'{n}.json').read_text(encoding='utf-8')) for n in names}
    after={n:json.loads((OUTPUT/'after'/f'{n}.json').read_text(encoding='utf-8')) for n in names}
    groups=dict(user_screenshots=['form','advertisement'],
                generated_text=[n for n in names if n.startswith('text_') and not n.startswith('text_with_')],
                generated_text_with_qr=[n for n in names if n.startswith('text_with_')],
                c_feedback=[n for n in names if n.startswith(('M','S'))])
    summary=dict(scope='Local feedback/synthetic regression, not independent test accuracy. Screenshots retain existing UI annotations.',
                 total_cases=len(names),groups={})
    for group, selected in groups.items():
        result=dict(cases=len(selected))
        for version,records in [('before',before),('after',after)]:
            rows=[metrics(records[n],'qr') for n in selected]
            result[version]={key:sum(r[key] for r in rows) for key in rows[0]}
        summary['groups'][group]=result
    # Check final bounded-color implementation against the recorded inference.
    # Detection and merge are unchanged, so the gate can be replayed exactly.
    mismatches=[]
    for name,path,_ in cases():
        image=read_image(path)
        replay=[]
        for region in before[name]['regions']:
            proposal=deepcopy(region)
            proposal['bbox']=proposal['coverage_compensation']['original_bbox']
            if candidate_evidence(image,proposal)['accepted']:
                replay.append(region['bbox'])
        actual=[r['bbox'] for r in after[name]['regions']]
        if replay!=actual:
            mismatches.append(name)
    summary['final_gate_replay_mismatches']=mismatches
    summary['unlabeled_candidate_counts']={n:[len(before[n]['regions']),len(after[n]['regions'])]
        for n in names if n.startswith(('R','example_')) or n=='low_contrast'}
    (OUTPUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    assert not mismatches, 'Final bounded gate differs from actual regression: '+str(mismatches)
    for group in ('user_screenshots','generated_text'):
        assert summary['groups'][group]['after']['predictions']==0, group
    for group in ('c_feedback','generated_text_with_qr'):
        assert summary['groups'][group]['before']['tp']==summary['groups'][group]['after']['tp'],group
    assert summary['unlabeled_candidate_counts']['low_contrast'][1]>0


if __name__=='__main__':
    main()
