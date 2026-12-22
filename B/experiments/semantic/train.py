import torch, re, json, unicodedata, hashlib
from torch import nn
from pathlib import Path
from collections import Counter
import os
out=Path(os.environ.get('PG_SEMANTIC_DIR', 'outputs/semantic')).resolve()

data=Path(os.environ.get('PG_SNAPSHOT_DATA',out/'data'))
def read(p):return json.loads(p.read_text(encoding='utf8'))
def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).lower()
classes=['ordinary','person_name','phone','address','email','id_number']
keys=['姓名|联系人$|收件人|申请人$|负责人$','电话|手机|联系方式','地址|住址|居住地','邮箱|电子邮件|e-?mail','身份证|证件号|公民身份号码']
def weak(doc):
    items=doc['document']
    by={x['id']:x for x in items}
    rows=[]
    for x in items:
        votes=set()
        if x['label']=='answer':
            for pair in x['linking']:
                for k in pair:
                    if k in by and by[k]['label']=='question':
                        label=norm(by[k]['text']).strip(':')
                        votes.update(i for i,p in enumerate(keys,1) if re.search(p,label))
            if 2 in votes and not re.fullmatch(r'1[3-9]\d{9}',norm(x['text'])):votes.remove(2)
        rows.append(dict(text=x['text'],bbox=x['box'],y=min(votes) if len(votes)==1 else 0))
    return rows
def features(rows):
    for a in rows:
        x,y,r,b=a['bbox']
        h=max(1,b-y)
        left=[];above=[]
        for j,z in enumerate(rows):
            if z is a:continue
            X,Y,R,B=z['bbox']
            if -.2*h<=x-R<12*h and min(b,B)-max(y,Y)>.4*h:left.append((x-R,j))
            if -.2*h<=y-B<4*h and min(r,R)>max(x,X):above.append((y-B+abs(x-X)/3,j))
        def near(v):return rows[min(v)[1]]['text'] if v else ''
        yield [re.sub('[a-z]','a',re.sub('[0-9]','0',norm(a['text']))),norm(near(left)),norm(near(above))]
class Net(nn.Module):
    def __init__(self,n):
        super().__init__()
        self.embed=nn.Embedding(n,32,padding_idx=0)
        self.conv=nn.Conv1d(32,64,3,padding=1)
        self.head=nn.Sequential(nn.Dropout(.25),nn.Linear(192,64),nn.ReLU(),nn.Linear(64,len(classes)))
    def forward(self,x):
        v=self.embed(x.flatten(0,1)).transpose(1,2)
        return self.head(self.conv(v).relu().amax(2).reshape(-1,192))
def encode(xs,vocab):
    return torch.tensor([[[vocab.get(c,1) for c in s[:32].ljust(32,'\0')] for s in row] for row in xs],device=device)
device='cuda' if torch.cuda.is_available() else 'cpu'
if __name__=='__main__':
    torch.set_num_threads(3)
    import sys
    seed=int(sys.argv[1]) if len(sys.argv)>1 else 42
    target=out/str(seed)
    target.mkdir(exist_ok=False)
    torch.manual_seed(seed)
    torch.backends.cudnn.deterministic=True
    src=out/'zh.val.json'
    val=read(src)['documents']
    src=out/'zh.train.json'
    docs=read(src)['documents']
    test=sorted((data/'annotations').glob('xfund_zh_val_*.json'))
    excluded={p.stem[6:] for p in test}
    train=[d for d in docs if d['id'] not in excluded]
    assert len(train)==149 and len({d['uid'] for d in docs+val})==199
    pages=[weak(d) for d in train]
    xs=[x for page in pages for x in features(page)]
    counts=Counter(c for row in xs for s in row for c in s)
    vocab={c:i+2 for i,c in enumerate(c for c,n in counts.items() if n>=2)}
    vocab['\0']=0
    X=encode(xs,vocab)
    y=torch.tensor([x['y'] for page in pages for x in page],device=device)
    support=y.bincount(minlength=len(classes))
    print(device,support.tolist(),flush=True)
    net=Net(len(vocab)+1).to(device)
    opt=torch.optim.AdamW(net.parameters(),lr=.004)
    loss=nn.CrossEntropyLoss(weight=support.clamp_min(1).float()**-.6)
    for epoch in range(20):
        for ix in torch.randperm(len(X),device=device).split(128):
            opt.zero_grad()
            l=loss(net(X[ix]),y[ix])
            l.backward()
            opt.step()
    net.eval()
    torch.save(dict(weights=net.cpu().state_dict(),vocab=vocab,classes=classes),target/'model.pt')
    net.to(device)
    results={}
    with torch.no_grad():
        for p in test:
            regions=read(data/'predictions'/p.name)['regions']
            probs=net(encode(list(features(regions)),vocab)).softmax(1)
            results[p.stem]=[dict(id=r['id'],category=classes[int(v.argmax())],score=float(v.max())) for r,v in zip(regions,probs.cpu())]
    (target/'scores.json').write_text(json.dumps(dict(source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),train=[d['id'] for d in train],support=dict(zip(classes,support.tolist())),torch=str(torch.__version__),device=device,results=results),indent=2))
