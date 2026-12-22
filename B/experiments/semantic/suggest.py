"""Offline region JSON -> experimental privacy suggestions. No OCR text in output."""
from ensemble import Ensemble,out,read,Path,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from photoguard_b import experimental_rules as dev,rules

def suggest(regions,model):
    votes=model.predict(regions)
    result=[]
    for r,v in zip(dev.apply_region_rules(regions),votes):
        categories={h['category'] for h in r['hits']}
        for c in set(v['votes'])-{'ordinary'}:
            if v['votes'].count(c)>=2 and (c!='address' or rules.field_value_valid(c,r['text'])):
                categories.add(c)
        if categories:
            result.append(dict(id=r['id'],bbox=r['bbox'],categories=sorted(categories)))
    return result

if __name__=='__main__':
    import json
    regions=read(Path(sys.argv[1]))['regions']
    print(json.dumps(suggest(regions,Ensemble(out))))
