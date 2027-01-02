"""Register an operator-downloaded official ONNX without overwriting any weight."""
import argparse
import math
import shutil
import time
import onnx
import f7

OFFICIAL='https://1drv.ms/u/s!AswpsDO2toNKqyUKwTiwXv2kaa8o?e=umfepO'
ANTELOPE='https://drive.google.com/file/d/18wEUfMNohBJ4K3Ly5wpTejPfDzp-8fI8/view?usp=sharing'
BUFFALO='https://github.com/deepinsight/insightface/releases/download/model-zoo/buffalo_l.zip'


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--onnx',required=True,type=f7.Path)
    ap.add_argument('--archive',type=f7.Path,help='Optional original official download archive')
    ap.add_argument('--source',choices=['scrfd_10g','antelopev2','buffalo_l'],default='scrfd_10g')
    args=ap.parse_args()
    model=onnx.load(str(args.onnx),load_external_data=False)
    onnx.checker.check_model(model)
    if any(t.data_location==onnx.TensorProto.EXTERNAL for t in model.graph.initializer):
        raise ValueError('External tensors unsupported; use original standalone official ONNX')
    # Metadata alone cannot authenticate a 10G model; retain operator source and hashes.
    count=sum(math.prod(t.dims) for t in model.graph.initializer)
    detector=f7.SCRFDDetector(args.onnx,f7.CFG['scrfd_size'],f7.CFG['scrfd_floor'])
    digest=f7.f6.sha(args.onnx)
    if f7.MODEL.exists():raise FileExistsError('Refusing to overwrite existing F7 weight')
    receipt=f7.MODEL.with_suffix('.source.json')
    if receipt.exists():raise FileExistsError('Refusing to overwrite source receipt')
    f7.MODEL.parent.mkdir(parents=True,exist_ok=True)
    # Exclusive creation; never replaces even in a concurrent import.
    with args.onnx.open('rb') as src, f7.MODEL.open('xb') as dst:shutil.copyfileobj(src,dst)
    assert f7.f6.sha(f7.MODEL)==digest
    from collections import Counter
    output_nodes={o:n for n in model.graph.node for o in n.output}
    record=dict(source_url={'scrfd_10g':OFFICIAL,'antelopev2':ANTELOPE,'buffalo_l':BUFFALO}[args.source],
        source_kind='operator-supplied official '+args.source+' detection ONNX',
        upstream='https://github.com/deepinsight/insightface/tree/master/detection/scrfd',
        original_path=str(args.onnx.resolve()),sha256=digest,initializer_elements=count,
        license='non-commercial research only; source code license does not license weights',
        upstream_published_sha256=None,authenticity='Source attested by operator; local SHA is integrity, not independent authentication',
        variant='SCRFD-10G BN KPS (detection and 5 landmarks); landmarks ignored' if count==4225835 and len(model.graph.output)==9 else 'Needs operator variant verification',
        producer=model.producer_name,opset=[x.version for x in model.opset_import],
        graph_ops=dict(Counter(n.op_type for n in model.graph.node)),
        output_producers={o.name:output_nodes[o.name].op_type for o in model.graph.output},
        archive_sha256=None,archive_note='Archive not supplied; user attested official buffalo_l.zip source' if args.source=='buffalo_l' else 'Archive not supplied',
        time_ns=time.time_ns(),metadata=detector.metadata())
    if args.archive:record.update(archive_path=str(args.archive.resolve()),archive_sha256=f7.f6.sha(args.archive))
    f7.write_json(receipt,record);print(f7.json.dumps(record,indent=2))


if __name__=='__main__':main()
