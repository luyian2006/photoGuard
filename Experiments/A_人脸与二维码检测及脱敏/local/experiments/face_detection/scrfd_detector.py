"""Detection-only SCRFD ONNX adapter; no insightface package or recognition code.

Contract follows upstream detection/scrfd/tools/scrfd.py (SCRFD subtree: Apache-2.0;
InsightFace root code policy: MIT). This is an independent compact adapter.
Weights have a separate non-commercial research license. See F7 plan.
"""
from pathlib import Path
import cv2
import numpy as np
import onnxruntime as ort
from f6 import array, clip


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
    from run_baseline import iou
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
        options = ort.SessionOptions()
        options.intra_op_num_threads = options.inter_op_num_threads = 1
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
