"""Run bounded real inference acceptance from A/, using only delivered files."""
import hashlib,io,json,platform,sys,time,unittest,contextlib,subprocess
from pathlib import Path
import numpy as np
from PIL import Image
from algorithms.image_io import read_image,save_image,save_mask
from algorithms.masks import build_mask
from algorithms.redaction import redact
from algorithms.visualization import draw_regions
from demo import run,parse_selection
from tools.run_outputs import create_run_dir
ROOT=Path(__file__).resolve().parents[1]
def main():
    run_dir=create_run_dir('acceptance')
    print(f'New acceptance output: {run_dir}',flush=True)
    evidence=run_dir/'evidence';evidence.mkdir()
    stream=io.StringIO();suite=unittest.defaultTestLoader.discover('tests',pattern='test_*.py')
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    (evidence/'unit.log').write_text(stream.getvalue(),encoding='utf-8')
    (evidence/'unit.json').write_text(json.dumps(dict(tests=result.testsRun,failures=len(result.failures),errors=len(result.errors))),encoding='utf-8')
    records=[];log=io.StringIO()
    for name in ['face.png','qr.png','mixed.png','multi_small_edge_occluded.png','blank.png','exif.jpg']:
        path=ROOT/'examples'/name;before=hashlib.sha256(path.read_bytes()).hexdigest();im=read_image(path);start=time.perf_counter()
        out=run_dir/'cases'/Path(name).stem
        with contextlib.redirect_stdout(log):r=run(path,out,'all')
        rs=r['regions'];json.dumps(rs,allow_nan=False)
        for v in rs:
            assert v['category'] in ['face','qr']
            assert len(v['bbox'])==4 and all(type(x) is int for x in v['bbox'])
            x1,y1,x2,y2=v['bbox'];assert 0<=x1<x2<=im.shape[1] and 0<=y1<y2<=im.shape[0]
            assert type(v['confidence']) is float if v['category']=='face' else v['confidence'] is None
        assert not any(r['counts'].values()) if name=='blank.png' else True
        if name in ['face.png','mixed.png','multi_small_edge_occluded.png']:assert r['counts']['face']>=1
        if name in ['qr.png','mixed.png','multi_small_edge_occluded.png']:assert r['counts']['qr']>=1
        if name=='multi_small_edge_occluded.png':assert r['counts']['face']>=2 and r['counts']['qr']>=2
        selection=[];partial='empty'
        for v in rs:
            try:build_mask(im.shape,rs,[v['id']]);selection=[v['id']];partial='selected '+v['id'];break
            except ValueError:partial='overlap correctly rejected'
        for label,selected in [('none',[]),('partial',selection),('all',[v['id'] for v in rs])]:
            mask=build_mask(im.shape,rs,selected);save_mask(out/f'{label}_mask.png',mask)
            for method in ['solid','mosaic','blur']:
                original=im.copy();redacted=redact(im,mask,method)
                np.testing.assert_array_equal(im,original);np.testing.assert_array_equal(redacted[mask==0],im[mask==0])
                save_image(out/f'{label}_{method}.png',redacted)
                np.testing.assert_array_equal(read_image(out/f'{label}_{method}.png'),redacted)
            (out/f'{label}_selection.json').write_text(json.dumps(dict(selected_ids=selected,partial_rule=partial)),encoding='utf-8')
        assert before==hashlib.sha256(path.read_bytes()).hexdigest()
        assert Image.open(out/'redacted.png').format=='PNG' and not Image.open(out/'redacted.png').getexif()
        display=[{k:v[k] for k in ['id','category','bbox','confidence']} for v in rs]
        # C contract: no valid perspective quadrilateral -> omit corners in display.
        (out/'C_display.json').write_text(json.dumps(dict(image=r['image'],detections=display),allow_nan=False,indent=2),encoding='utf-8')
        for p in out.glob('*.json'):
            d=json.loads(p.read_text(encoding='utf-8'))
            if 'input' in d:d['input']='examples/'+name;p.write_text(json.dumps(d,indent=2),encoding='utf-8')
        records.append(dict(case=name,expected='valid C JSON; original unchanged; mask-exterior exact; PNG all methods and selections',status='PASS',counts=r['counts'],partial=partial,seconds=time.perf_counter()-start))
        print(name,r['counts'],'PASS',flush=True)
    (evidence/'e2e.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
    (evidence/'e2e.log').write_text(log.getvalue().replace(str(ROOT),'<A>'),encoding='utf-8')
    freeze=subprocess.run([sys.executable,'-m','pip','freeze'],capture_output=True,text=True,check=True).stdout
    (run_dir/'environment.freeze.txt').write_text(freeze,encoding='utf-8')
    from importlib.metadata import version
    (evidence/'environment.json').write_text(json.dumps(dict(python=platform.python_version(),platform=platform.platform(),packages={k:version(k) for k in ['numpy','Pillow','opencv-python','onnxruntime','torch','torchvision','ultralytics','onnx','qrcode']},isolated_prefix=sys.prefix!=sys.base_prefix,system_site_packages=False),indent=2),encoding='utf-8')
    assert result.wasSuccessful()
if __name__=='__main__':main()
