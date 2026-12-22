"""OCR-only receipt mirror pressure test, never a privacy accuracy report."""
import argparse
import json
from pathlib import Path
import sys
import time

from PIL import Image
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from photoguard_b.evaluation import analyze,ratios
from photoguard_b.experimental_rules import apply_region_rules
from experiment_runner import reserve_output,sha256,write_json,provenance
from ocr_worker import ProcessDetector


def run(source,output):
    source=Path(source);destination=reserve_output(output)
    ledger=json.loads((source/'download.json').read_text(encoding='utf-8'))
    for record in ledger['records']:
        if record['status']=='ok' and sha256(source/record['path'])!=record['sha256']:
            raise ValueError('Source hash mismatch')
    report={'scope':'SROIE third-party mirror, first numeric IDs; exploratory OCR only',
        'source_manifest_sha256':sha256(source/'download.json'),'source':str(source),
        'provenance':provenance(),'per_image':[],'status':'running',
        'limitations':ledger['limitations']+' Key address/company fields are commercial entities, not personal privacy truth.'}
    detector=ProcessDetector(timeout=90,startup_timeout=120)
    try:
        for image_path in sorted((source/'data/img').glob('*.jpg')):
            csv_path=source/'data/box'/(image_path.stem+'.csv')
            if not csv_path.is_file():continue
            truth=[]
            for index,line in enumerate(csv_path.read_text(encoding='utf-8-sig').splitlines()):
                if not line.strip():continue
                pieces=line.split(',',8)
                if len(pieces)!=9:raise ValueError('Invalid OCR annotation')
                coords=list(map(int,pieces[:8]));text=pieces[8]
                truth.append({'id':str(index),'text':text,'category':'uncertain','ignore':False,
                              'polygon':[[coords[i],coords[i+1]] for i in range(0,8,2)]})
            start=time.perf_counter()
            try:
                with Image.open(image_path) as image:bgr=np.asarray(image.convert('RGB'))[:,:,::-1].copy()
                regions=detector.detect(bgr);status='ok';failure=None
            except Exception as exc:regions=[];status='failed';failure=str(exc)
            analysis=analyze(truth,regions,sensitive_enabled=False)
            pp=destination/'predictions'/(image_path.stem+'.json')
            write_json(pp,{'image_sha256':sha256(image_path),'regions':regions,'candidate_regions':apply_region_rules(regions),'status':status,'failure':failure})
            report['per_image'].append({'id':image_path.stem,'status':status,'failure':failure,
                'seconds':time.perf_counter()-start,'ocr_detection':analysis['ocr_detection'],
                'recognition':analysis['recognition'],'prediction_sha256':sha256(pp)})
            write_json(destination/'report.json',report)
            print(image_path.stem,status,len(regions),flush=True)
    finally:detector.close()
    rows=report['per_image'];counts={k:sum(r['ocr_detection'][k] for r in rows) for k in ('tp','fp','fn')}
    chars=sum(r['recognition']['normalized_characters'] for r in rows);denom=counts['tp']+counts['fn']
    report.update(status='completed_with_failures' if any(r['status']!='ok' for r in rows) else 'completed',
        summary={'images':len(rows),'failed_images':sum(r['status']!='ok' for r in rows),
                 'ocr_detection':ratios(**counts),'matched_nfkc_cer':sum(r['recognition']['normalized_edits'] for r in rows)/chars if chars else None,
                 'truth_regions':denom,'joint_nfkc_correct':sum(r['recognition']['normalized_exact'] for r in rows),
                 'joint_success':sum(r['recognition']['normalized_exact'] for r in rows)/denom if denom else None})
    write_json(destination/'report.json',report)
    print(json.dumps(report['summary']),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();run(args.source,args.output)
