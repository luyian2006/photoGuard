"""Score the same OCR regions with three checkpoints, without importing Paddle."""
from train import Net,encode,features,read,out,data,device,torch
import sys,json
from pathlib import Path

class Ensemble:
    def __init__(self,folder):
        self.models=[]
        for seed in (42,43,44):
            path=folder/str(seed)/'model.pt'
            ck=torch.load(path,map_location='cpu',weights_only=True)
            net=Net(len(ck['vocab'])+1)
            net.load_state_dict(ck['weights'])
            self.models.append((net.eval().to(device),ck['vocab'],ck['classes']))

    @torch.no_grad()
    def predict(self,regions):
        if not regions:return []
        xs=list(features(regions))
        votes=[[] for _ in xs]
        for net,vocab,names in self.models:
            prob=net(encode(xs,vocab)).softmax(1).cpu()
            for v,p in zip(votes,prob):
                v.append(names[int(p.argmax())] if p.max()>=.9 else 'ordinary')
        return [dict(id=r['id'],votes=v) for r,v in zip(regions,votes)]

if __name__=='__main__':
    torch.set_num_threads(3)
    folder=Path(sys.argv[1])
    model=Ensemble(folder)
    pattern=sys.argv[3] if len(sys.argv)>3 else 'xfund_zh_val_*'
    results={p.stem:model.predict(read(p)['regions']) for p in sorted((data/'predictions').glob(pattern+'.json'))}
    assert results
    Path(sys.argv[2]).write_text(json.dumps(results,indent=2))
