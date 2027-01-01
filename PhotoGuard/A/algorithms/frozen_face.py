# Frozen detector math; session threading can be enabled for the local UI.
import os
from pathlib import Path
import cv2, numpy as np, onnxruntime as ort
def _session_options():
    options = ort.SessionOptions()
    options.inter_op_num_threads = 1
    options.intra_op_num_threads = int(os.getenv("PHOTOGUARD_FACE_THREADS", "1"))
    if not 1 <= options.intra_op_num_threads <= 4:
        raise ValueError("PHOTOGUARD_FACE_THREADS must be 1..4")
    if options.intra_op_num_threads > 1:
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return options


CFG = dict(yunet_floor=.01)
def array(a): return np.asarray(a, np.float32).reshape(-1,5)

def nms(a, threshold):
    a = array(a)
    a = a[np.isfinite(a).all(1) & ((a[:,2:4]-a[:,:2])>0).all(1)]
    if not len(a): return a
    ids = cv2.dnn.NMSBoxes(np.c_[a[:,:2],a[:,2:4]-a[:,:2]].tolist(),a[:,4].tolist(),0.,threshold,top_k=0)
    return a[np.asarray(ids,int).reshape(-1)]

def clip(a,w,h):
    a=array(a).copy(); a[:,[0,2]]=a[:,[0,2]].clip(0,w); a[:,[1,3]]=a[:,[1,3]].clip(0,h)
    return a[((a[:,2:4]-a[:,:2])>0).all(1)]
def iou(box, boxes):
    boxes=np.asarray(boxes,dtype=float).reshape(-1,4)
    inter=np.maximum(0,np.minimum(box[2:],boxes[:,2:])-np.maximum(box[:2],boxes[:,:2])).prod(1)
    areas=np.maximum(0,boxes[:,2:]-boxes[:,:2]).prod(1)
    return inter/np.maximum(1e-12,areas+np.prod(np.maximum(0,np.array(box[2:])-box[:2]))-inter)
def prepare(image, size):
    h, w = image.shape[:2]
    scale = size / max(h, w)
    nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
    canvas = np.zeros((size, size, 3), np.uint8)
    canvas[:nh, :nw] = cv2.resize(image, (nw, nh))
    blob = cv2.dnn.blobFromImage(canvas, 1 / 128., (size, size),
                                 (127.5, 127.5, 127.5), swapRB=True)
    return blob, (nw / w, nh / h)

def decode(outputs, size, floor):
    # Official output ordering: scores(s8,s16,s32), ltrb(s8,s16,s32), optional KPS.
    if len(outputs) not in (6, 9):
        raise ValueError('Expected 10G SCRFD 6/9 outputs, not a recognition/other model')
    rows = []
    for k, stride in enumerate((8, 16, 32)):
        scores = np.asarray(outputs[k]).reshape(-1)
        distances = np.asarray(outputs[k + 3]).reshape(-1, 4) * stride
        centers = np.stack(np.mgrid[:size // stride, :size // stride][::-1], -1)
        centers = np.repeat(centers.reshape(-1, 2) * stride, 2, axis=0)
        if len(scores) != len(centers) or len(distances) != len(centers):
            raise ValueError('SCRFD stride/anchor/output shape mismatch')
        if not np.isfinite(scores).all() or (scores < 0).any() or (scores > 1).any():
            raise ValueError('Expected exported sigmoid face scores in [0,1]; no extra sigmoid')
        if not np.isfinite(distances).all():
            raise ValueError('Nonfinite SCRFD distances')
        keep = scores >= floor
        c, d = centers[keep], distances[keep]
        rows.extend(np.c_[c - d[:, :2], c + d[:, 2:], scores[keep]].tolist())
    return array(rows)

def near_duplicates(rows):
    """Conservative within-SCRFD suppression; retain crowded neighboring faces."""
    a = array(rows)
    a = a[np.isfinite(a).all(1) & ((a[:, 2:4] - a[:, :2]) > 0).all(1)]
    a = a[np.argsort(-a[:, 4], kind='stable')]
    if not len(a): return a
    # A duplicate must have center distance <= .05 * CURRENT box side.
    # A spatial index queries a conservative superset, then applies the original
    # float32 predicates exactly. It changes neither threshold nor greedy order.
    cell=max(1.,float(a[:,:4].max())/128)
    buckets={};keep=[]
    for index,p in enumerate(a):
        pw=p[2:4]-p[:2];center=(p[:2]+p[2:4])/2
        lo=np.floor((center-.05*pw)/cell).astype(int)-1
        hi=np.floor((center+.05*pw)/cell).astype(int)+1
        nearby=[j for y in range(lo[1],hi[1]+1) for x in range(lo[0],hi[0]+1)
                for j in buckets.get((x,y),())]
        if nearby:
            b=a[nearby];wh=b[:,2:4]-b[:,:2]
            ratio=np.minimum(wh.prod(1),pw.prod())/np.maximum(wh.prod(1),pw.prod())
            centers=np.abs((b[:,:2]+b[:,2:4]-p[:2]-p[2:4])/2)
            same=(iou(p[:4],b[:,:4])>=.85)&(ratio>=.85)
            same&=(centers<=.05*np.minimum(wh,pw)).all(1)
            if same.any(): continue
        keep.append(index)
        key=tuple(np.floor(center/cell).astype(int))
        buckets.setdefault(key,[]).append(index)
    return a[keep]

class SCRFDDetector:
    def __init__(self, path, size=1280, floor=.01):
        if size % 32: raise ValueError('size must be multiple of 32')
        options = _session_options()
        self.net = ort.InferenceSession(Path(path).read_bytes(), options,
                                        providers=['CPUExecutionProvider'])
        inputs = self.net.get_inputs()
        if len(inputs) != 1 or len(inputs[0].shape) != 4 or inputs[0].shape[1] != 3:
            raise ValueError('Expected one NCHW RGB input')
        for axis in inputs[0].shape[2:]:
            if isinstance(axis, int) and axis != size:
                raise ValueError(f'Fixed model input {inputs[0].shape}; requested {size}. Use dynamic official ONNX; no silent resize policy change.')
        if len(self.net.get_outputs()) not in (6, 9): raise ValueError('Not SCRFD 10G output contract')
        self.input_name, self.size, self.floor = inputs[0].name, size, floor

    def metadata(self):
        return dict(input=[dict(name=x.name, shape=x.shape, type=x.type) for x in self.net.get_inputs()],
                    outputs=[dict(name=x.name, shape=x.shape, type=x.type) for x in self.net.get_outputs()],
                    providers=self.net.get_providers())

    def detect(self, image):
        blob, (sx, sy) = prepare(image, self.size)
        rows = decode(self.net.run(None, {self.input_name: blob}), self.size, self.floor)
        # Integer resize rounding gives slightly different x/y scales; invert both exactly.
        rows[:, [0, 2]] /= sx
        rows[:, [1, 3]] /= sy
        rows = clip(rows, image.shape[1], image.shape[0])
        return near_duplicates(rows)
class Detector:
    def __init__(self,path):
        opt = _session_options()
        self.net=ort.InferenceSession(path.read_bytes(),sess_options=opt,providers=['CPUExecutionProvider'])
    def raw(self,image):
        names=[f'{head}_{s}' for head in ['cls','obj','bbox','kps'] for s in [8,16,32]]
        return dict(zip(names,self.net.run(names,{self.net.get_inputs()[0].name:cv2.dnn.blobFromImage(image)})))

def raw_a(d, image):
    h,w=image.shape[:2]
    pad=cv2.copyMakeBorder(image,0,(-h)%32,0,(-w)%32,cv2.BORDER_CONSTANT)
    raw=d.raw(pad);rows=[]
    for s in [8,16,32]:
        score=np.sqrt(np.clip(raw[f'cls_{s}'].reshape(-1),0,1)*np.clip(raw[f'obj_{s}'].reshape(-1),0,1))
        v=raw[f'bbox_{s}'].reshape(-1,4);yy,xx=np.mgrid[:pad.shape[0]//s,:pad.shape[1]//s]
        assert len(score)==len(xx.ravel())
        keep=score>=CFG['yunet_floor'];center=v[keep,:2]*s+np.c_[xx.ravel(),yy.ravel()][keep]*s
        wh=np.exp(v[keep,2:])*s;rows.extend(np.c_[center-wh/2,center+wh/2,score[keep]].tolist())
    return array(rows)

def fuse(a, b):
    """Never compare cross-model raw scores. A prefix preserves A greedy matches.

    Only bit-identical rectangles are removed. No global IoU NMS or averaging.
    Ordinal scores encode a fixed source priority for the frozen score-sort matcher;
    they are NOT probabilities and may not be thresholded or used for AP.
    """
    rows, provenance, seen = [], [], {}
    for source, boxes in [('A',a),('B',b)]:
        boxes = array(boxes)
        for p in boxes[np.argsort(-boxes[:,4], kind='stable')]:
            key = tuple(float(x) for x in p[:4])
            origin = dict(source=source, score=float(p[4]))
            if key in seen:
                provenance[seen[key]].append(origin)
            else:
                seen[key] = len(rows); rows.append(p.tolist()); provenance.append([origin])
    p = array(rows)
    if len(p): p[:,4] = np.arange(len(p),0,-1,dtype=np.float32)/(len(p)+1)
    return p, provenance
