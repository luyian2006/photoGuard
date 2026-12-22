"""Paired mobile/server recognition on fixed FUNSD linked-answer word crops."""
import argparse
from functools import partial
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from photoguard_b.evaluation import recognition_pair
from experiment_runner import reserve_output,sha256,write_json
from ocr_worker import ProcessDetector


def recognition_worker(connection,model_name,model_dir):
    try:
        os.environ.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK','True')
        from paddleocr import TextRecognition
        start=time.perf_counter()
        model=TextRecognition(model_name=model_name,model_dir=model_dir,device='cpu',enable_mkldnn=False,cpu_threads=4)
        connection.send(('ready',time.perf_counter()-start))
        while True:
            image=connection.recv()
            result=list(model.predict(image))
            connection.send(('ok',[{'text':r['rec_text'],'score':float(r['rec_score'])} for r in result]))
    except (EOFError,BrokenPipeError):pass
    except Exception as exc:
        try:connection.send(('error',{'type':type(exc).__name__,'message':str(exc)}))
        except (EOFError,BrokenPipeError):pass
    finally:connection.close()


def run(forms,server,output,count):
    destination=reserve_output(output)
    forms=Path(forms);server=Path(server)
    selection=json.loads((forms/'report.json').read_text(encoding='utf-8'))['images']
    crops=[]
    # Round-robin across documents avoids selecting all crops from one form.
    queues=[]
    for entry in selection:
        doc=json.loads((forms/'upstream_annotations'/(entry['id']+'.json')).read_text(encoding='utf-8'))
        rows=[]
        for entity in doc['form']:
            if entity['id'] not in entry['linked_answer_ids']:continue
            for word in entity.get('words',[]):
                text=word.get('text','').strip();a,b,c,d=word['box']
                if text and c>a and d>b:rows.append((entry,word))
        queues.append(rows)
    for offset in range(max(map(len,queues))):
        for queue in queues:
            if offset>=len(queue):continue
            entry,word=queue[offset]
            with Image.open(forms/entry['image']) as image:
                a,b,c,d=word['box']
                crop=image.convert('RGB').crop((max(0,a-2),max(0,b-2),min(image.width,c+2),min(image.height,d+2)))
            path=destination/'crops'/(str(len(crops)).zfill(3)+'.png');path.parent.mkdir(exist_ok=True);crop.save(path)
            crops.append({'form_id':entry['id'],'text':word['text'],'box':word['box'],
                          'crop':str(path.relative_to(destination)),'sha256':sha256(path)})
            if len(crops)>=count:break
        if len(crops)>=count:break
    models={'mobile':('PP-OCRv5_mobile_rec',ROOT/'models/paddlex/official_models/PP-OCRv5_mobile_rec'),
            'server':('PP-OCRv5_server_rec',server)}
    report={'scope':'FUNSD linked-answer word crops, recognition only; not end-to-end OCR/privacy accuracy',
        'selection':'round robin lexicographic selected forms, original entity/word order; no model-based filtering',
        'count':len(crops),'crops':crops,'models':{},'results':{},
        'limitations':'Small label-selected English subset, public training overlap unknown; not a cross-language ranking. First invocation includes lazy startup/IPC; timings are diagnostic only.'}
    write_json(destination/'report.json',report)
    for tag,(name,path) in models.items():
        path=path.resolve()
        report['models'][tag]={'name':name,'dir':str(path),'files_sha256':{p.name:sha256(p) for p in path.iterdir() if p.is_file()}}
        detector=ProcessDetector(timeout=30,startup_timeout=120,worker_target=partial(recognition_worker,model_name=name,model_dir=str(path)))
        rows=[]
        try:
            for i,item in enumerate(crops):
                start=time.perf_counter()
                try:
                    with Image.open(destination/item['crop']) as image:bgr=np.asarray(image.convert('RGB'))[:,:,::-1].copy()
                    result=detector.detect(bgr)
                    if len(result)!=1:raise ValueError('Expected one recognition result')
                    actual=result[0]['text'];status='ok';failure=None
                except Exception as exc:actual='';status='failed';failure=str(exc)
                rows.append({'crop_index':i,'status':status,'failure':failure,'actual_text':actual,
                    'seconds':time.perf_counter()-start,**recognition_pair(item['text'],actual)})
                report['results'][tag]={'rows':rows,'status':'running'}
                write_json(destination/'report.json',report)
        finally:detector.close()
        chars=sum(r['normalized_characters'] for r in rows)
        report['results'][tag].update(status='completed',failed=sum(r['status']!='ok' for r in rows),
            normalized_exact=sum(r['normalized_exact'] for r in rows),
            normalized_cer=sum(r['normalized_edits'] for r in rows)/chars if chars else None,
            worker_events=detector.events)
        write_json(destination/'report.json',report)
        print(tag,{k:v for k,v in report['results'][tag].items() if k not in ('rows','worker_events')},flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--forms',type=Path,required=True)
    parser.add_argument('--server',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--count',type=int,default=32)
    args=parser.parse_args()
    if not 1<=args.count<=200:parser.error('count must be in [1,200]')
    run(args.forms,args.server,args.output,args.count)
