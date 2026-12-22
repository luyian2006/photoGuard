"""Evaluate an isolated FUNSD pressure subset using existing local mobile OCR."""
import argparse
import json
from pathlib import Path
import re
import sys
import time
import unicodedata
import zipfile

from PIL import Image
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from photoguard_b.evaluation import analyze, ratios
from photoguard_b.experimental_rules import apply_region_rules
from experiment_runner import reserve_output, sha256, write_json, provenance
from ocr_worker import ProcessDetector


def run(archive_path,output,count):
    destination=reserve_output(output)
    candidates=[]
    with zipfile.ZipFile(archive_path) as archive:
        names=set(archive.namelist())
        for name in sorted(names):
            if not name.startswith('dataset/testing_data/annotations/') or not name.endswith('.json'):
                continue
            doc=json.loads(archive.read(name))
            keys=[r for r in doc['form'] if r['label']=='question' and
                  re.search(r'\b(name|address|phone|telephone|fax|contact|account)\b',r.get('text',''),re.I)]
            linked={v for r in keys for pair in r.get('linking',[]) for v in pair}
            answers=[r for r in doc['form'] if r['id'] in linked and r['label']=='answer']
            if not answers:
                continue
            image_name=name.replace('/annotations/','/images/').replace('.json','.png')
            if image_name not in names:
                continue
            candidates.append((name,image_name,doc,keys,answers))
        if not candidates:
            raise ValueError('No eligible FUNSD test forms')
        selected=candidates[:count]
        selection=[]
        for name,image_name,doc,keys,answers in selected:
            identifier=Path(name).stem
            image_path=destination/'images'/(identifier+'.png')
            image_path.parent.mkdir(exist_ok=True)
            image_path.write_bytes(archive.read(image_name))
            write_json(destination/'upstream_annotations'/(identifier+'.json'),doc)
            selection.append({'id':identifier,'image':str(image_path.relative_to(destination)),
                'image_sha256':sha256(image_path),'annotation_sha256':sha256(destination/'upstream_annotations'/(identifier+'.json')),
                'field_ids':[r['id'] for r in keys],'linked_answer_ids':[r['id'] for r in answers]})
    report={'schema_version':1,'status':'running','source':'https://guillaumejaume.github.io/FUNSD/',
        'archive_sha256':sha256(archive_path),'official_split':'testing_data','eligible_forms':len(candidates),
        'selection':'lexicographic original ID, first N with explicit sensitive-field question and linked answer; selection uses labels not model output',
        'images':selection,'per_image':[],'provenance':provenance(),
        'limitations':'Exploratory label-selected English forms subset, not full official benchmark. OCR labels only; linked field answers are weak privacy evidence, not independently reviewed privacy truth. Public model pretraining overlap unknown. Region IoU suffers word/line granularity. No training.'}
    write_json(destination/'report.json',report)
    detector=ProcessDetector(timeout=90,startup_timeout=120)
    try:
        for entry in selection:
            doc=json.loads((destination/'upstream_annotations'/(entry['id']+'.json')).read_text(encoding='utf-8'))
            truth=[]
            for region in doc['form']:
                x1,y1,x2,y2=region['box']
                if x2<=x1 or y2<=y1 or not region.get('text','').strip():continue
                truth.append({'id':str(region['id']),'text':region['text'],'category':'uncertain',
                    'polygon':[[x1,y1],[x2,y1],[x2,y2],[x1,y2]],'ignore':False})
            start=time.perf_counter()
            try:
                with Image.open(destination/entry['image']) as image:
                    bgr=np.asarray(image.convert('RGB'))[:,:,::-1].copy()
                prediction=detector.detect(bgr)
                status='ok';failure=None
            except Exception as exc:
                prediction=[];status='failed';failure={'type':type(exc).__name__,'message':str(exc)}
            seconds=time.perf_counter()-start
            analysis=analyze(truth,prediction,sensitive_enabled=False)
            candidate=apply_region_rules(prediction)
            pp=destination/'predictions'/(entry['id']+'.json')
            write_json(pp,{'status':status,'failure':failure,'image_sha256':entry['image_sha256'],'regions':prediction,
                           'candidate_regions':candidate,'seconds':seconds})
            pairs=analysis['recognition']
            report['per_image'].append({'id':entry['id'],'status':status,'failure':failure,'seconds':seconds,
                'prediction_sha256':sha256(pp),'ocr_detection':analysis['ocr_detection'],'recognition':pairs,
                'truth_regions':len(truth),'joint_nfkc_correct':pairs['normalized_exact'],
                'candidate_sensitive_regions':sum(bool(r['hits']) for r in candidate),
                'note':'Candidate count is not privacy accuracy'})
            write_json(report_path:=destination/'report.json',report)
            print(entry['id'],status,'regions',len(prediction),'seconds',round(seconds,2),flush=True)
    finally:
        detector.close()
    rows=report['per_image'];tp=sum(r['ocr_detection']['tp'] for r in rows);fp=sum(r['ocr_detection']['fp'] for r in rows);fn=sum(r['ocr_detection']['fn'] for r in rows)
    chars=sum(r['recognition']['normalized_characters'] for r in rows)
    n=sum(r['truth_regions'] for r in rows);correct=sum(r['joint_nfkc_correct'] for r in rows)
    report.update(status='completed_with_failures' if any(r['status']!='ok' for r in rows) else 'completed',
        summary={'images':len(rows),'failed_images':sum(r['status']!='ok' for r in rows),
                 'ocr_detection':ratios(tp,fp,fn),'matched_nfkc_cer':sum(r['recognition']['normalized_edits'] for r in rows)/chars if chars else None,
                 'joint_nfkc_correct':correct,'truth_regions':n,'joint_success':correct/n if n else None},
        worker_events=detector.events)
    write_json(destination/'report.json',report)
    print(json.dumps(report['summary']),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--count',type=int,default=8)
    args=parser.parse_args()
    if not 1<=args.count<=50:parser.error('count must be in [1,50]')
    run(args.archive,args.output,args.count)
