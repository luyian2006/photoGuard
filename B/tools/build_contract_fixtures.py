"""Build deterministic fictional C fixtures, never read experiment annotations."""
import html
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from photoguard_b.rules import apply_region_rules, RULE_VERSION
from photoguard_b.c_adapter import to_c_display


def write(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    dest = ROOT / 'contracts/fixtures'
    dest.mkdir(parents=True,exist_ok=True)
    cases = {
        'candidate': [('Email: demo@example.com',[30,60,500,110])],
        'mixed': [('邮箱：demo@example.com 手机：13800138000',[30,60,900,110]),
                  ('姓名：张三',[30,160,300,210]), ('商品型号：PG-DEMO-42',[30,260,500,310])],
        'separate_name': [('姓名：',[30,60,110,100]),('张三',[130,60,210,100])],
        'ordinary': [('Welcome to PhotoGuard',[30,60,500,110]),('商品型号：PG-DEMO-42',[30,160,500,210])],
        'no_text': [],
    }
    index={'contract_version':'1.0','rule_version':RULE_VERSION,
           'notice':'Fictional hand-authored fixtures; not model output or evaluation evidence.', 'cases':{}}
    for name,items in cases.items():
        raw=[]
        for i,(text,b) in enumerate(items,1):
            x1,y1,x2,y2=b
            corners=[[x1,y1],[x2,y1],[x2,y2],[x1,y2]]
            if name=='mixed' and i==1:
                corners=[[x1,y1+8],[x2,y1],[x2,y2-8],[x1,y2]]
            raw.append({'id':f'T{i:04d}','category':'text','bbox':b,'corners':corners,
                        'text':text,'confidence':0.95,'source':'fictional_fixture'})
        raw=apply_region_rules(raw)
        write(dest/(name+'.regions.json'),raw)
        write(dest/(name+'.display.json'),to_c_display(raw,960,400))
        svg=['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="400" viewBox="0 0 960 400">',
             '<rect width="960" height="400" fill="#f2f5f8"/>']
        for r in raw:
            b=r['bbox'];text=html.escape(r['text'])
            # Draw inside fixture bbox; fonts may differ by browser, geometry is synthetic.
            tilt=' transform="rotate(-0.5 30 90)"' if name=='mixed' and r['id']=='T0001' else ''
            svg.append(f'<text x="{b[0]+5}" y="{b[3]-12}" font-family="sans-serif" font-size="25"{tilt}>{text}</text>')
        svg.append('</svg>')
        (dest/(name+'.svg')).write_text('\n'.join(svg),encoding='utf-8')
        index['cases'][name]={'display':name+'.display.json','regions':name+'.regions.json','image':name+'.svg'}
    for name,code,message in [('invalid_image','INVALID_IMAGE','模拟：图像格式非法'),
                              ('model_unavailable','MODEL_UNAVAILABLE','模拟：模型未就绪'),
                              ('ocr_failed','OCR_FAILED','模拟：文字识别失败')]:
        index['cases'][name]={'error':{'code':code,'message':message}}
    write(dest/'index.json',index)
    print('Built 5 successful cases and 3 error cases; no OCR/model loaded.')


if __name__=='__main__':main()
