from pathlib import Path
from collections import Counter
import json,sys
import os
out=Path(os.environ.get('PG_SEMANTIC_DIR', 'outputs/semantic')).resolve()
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from photoguard_b.evaluation import match_regions,ratios
from photoguard_b import experimental_rules as dev, rules
data=Path(os.environ.get('PG_SNAPSHOT_DATA',out/'data'))
def read(p):return json.loads(p.read_text(encoding='utf8'))
cats=rules.SENSITIVE_TYPES
classes=['person_name','phone','address','email','id_number']
runs={Path(p).stem:read(Path(p)) for p in sys.argv[1:]}
stats={}
synthetic=Path(sys.argv[1]).stem.startswith('synthetic')
pattern='synthetic*.json' if synthetic else 'xfund_zh_val_*.json'
for path in sorted((data/'annotations').glob(pattern)):
    truth=[r for r in read(path)['regions'] if not r['ignore']]
    pred=read(data/'predictions'/path.name)['regions']
    modes={k:[{h['category'] for h in r['hits']} for r in module.apply_region_rules(pred)] for k,module in [('v2',rules),('dev3',dev)]}
    modes['geometry']=[set(classes) for _ in pred]
    for name,scores in runs.items():
        votes=scores[path.stem]
        assert [v['id'] for v in votes]==[r['id'] for r in pred]
        for n in (2,3):
            modes[name+str(n)]=[s|{c for c in classes if v['votes'].count(c)>=n} for v,s in zip(votes,modes['dev3'])]
        modes[name+'guard']=[base|{c for c in classes if v['votes'].count(c)>=2 and
            (c!='address' or rules.field_value_valid('address',row['text']))}
            for v,base,row in zip(votes,modes['dev3'],pred)]
    for mode,hits in modes.items():
        d=stats.setdefault(mode,dict(categories={},pages={},errors=[]))
        page=Counter(tp=0,fp=0,fn=0)
        for c in classes:
            gt=[g for g in truth if g['category']==c]
            cand=[p for p,h in zip(pred,hits) if c in h]
            matched,fn,fp=match_regions(gt,cand)
            count=dict(tp=len(matched),fp=len(fp),fn=len(fn))
            d['categories'].setdefault(c,Counter()).update(count)
            page.update(count)
            for kind,idx,items in [('fp',fp,cand),('fn',fn,gt)]:
                d['errors'].extend([path.stem,c,kind,items[i]['id']] for i in idx)
        d['pages'][path.stem]=page
if not stats: raise ValueError('No matching snapshot annotations')
for name,d in stats.items():
    total=Counter(tp=0,fp=0,fn=0)
    for page in d['pages'].values():total.update(page)
    d['micro']=ratios(**total)

    print(name,d['micro'])
(out / (('synthetic_' if synthetic else 'comparison_')+str(len(runs))+'.json')).write_text(json.dumps(stats,indent=2))
