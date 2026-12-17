"""Offline integrity and architecture inventory. Does not execute recognition."""
import json
from pathlib import Path
import onnx
from algorithms.model_config import model_path
from algorithms.qr_detector import _load
from tools.run_outputs import create_run_dir
def main():
    run_dir=create_run_dir('check_models')
    records={}
    for key in ['yunet','scrfd']:
        p=model_path(key);m=onnx.load(str(p));onnx.checker.check_model(m)
        records[key]=dict(sha256_verified=True,opset=[o.version for o in m.opset_import],initializer_elements=sum(__import__('math').prod(x.dims) for x in m.graph.initializer),
                         inputs=[dict(name=x.name,shape=[d.dim_value or d.dim_param for d in x.type.tensor_type.shape.dim]) for x in m.graph.input],outputs=[x.name for x in m.graph.output])
    model=_load(model_path('qr'))
    records['qr']=dict(sha256_verified=True,classes=model.names,parameters=sum(p.numel() for p in model.model.parameters()),architecture=model.model.yaml,task=model.task)
    (run_dir/'model_inventory.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
    print(f'PASS frozen models integrity/architecture; new output: {run_dir}')
if __name__=='__main__':main()
