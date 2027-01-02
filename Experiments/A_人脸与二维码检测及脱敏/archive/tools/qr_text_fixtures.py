"""Deterministic Chinese text fixtures; no external images or text recognition."""
import json
from pathlib import Path


def generate():
    from PIL import Image, ImageDraw, ImageFont
    from tools.qr_text_regression import ROOT, OUTPUT
    folder=OUTPUT/'fixtures'
    folder.mkdir(parents=True,exist_ok=True)
    font_path=Path('C:/Windows/Fonts/msyh.ttc')
    if not font_path.exists():
        raise FileNotFoundError('Chinese fixture font missing: '+str(font_path))
    rows=[]
    for index in range(12):
        red=index%2==1
        background=(230,10,10) if red else (255,255,255)
        foreground=(255,255,0) if red else (0,0,0)
        image=Image.new('RGB',(640,720),background)
        draw=ImageDraw.Draw(image)
        size=(14,22,32,46,60,78)[index//2]
        font=ImageFont.truetype(str(font_path),size)
        words=('录用人员登记表','学历情况 法学 同意','回目田同 回目田同','促销 只为销量 库存充足','质量保证 闪电发货','AB0123456789 QQ 微信')
        for y in range(12,700,size+12):
            draw.text((18,y),words[(y//(size+12))%len(words)],fill=foreground,font=font)
        if not red:
            for x in (8,125,315,632):draw.line((x,8,x,712),fill=(80,80,80),width=1)
            for y in range(8,713,80):draw.line((8,y,632,y),fill=(80,80,80),width=1)
        else:
            for y,word in zip(range(120,600,size+4),'低价促销'):
                draw.text((570,y),word,fill=foreground,font=font)
        name=f'text_{index:02d}'
        path=folder/f'{name}.png'
        image.save(path)
        rows.append(dict(n=name,path=str(path),w=640,h=720,gt=[]))
        if index in (2,5,8,11):
            # Protect real QR next to dense text; the 80px case protects small codes.
            qr=Image.open(ROOT/'examples/qr_fullframe_failure.png').convert('RGB')
            side=80 if index==2 else 180
            qr=qr.resize((side,side),Image.Resampling.NEAREST)
            image.paste(qr,(360,300))
            name=f'text_with_qr_{index:02d}'
            path=folder/f'{name}.png'
            image.save(path)
            # Exact outer code location excluding its white quiet zone.
            pixels=qr.convert('L')
            import numpy as np
            yy,xx=np.where(np.asarray(pixels)<128)
            box=[360+int(xx.min()),300+int(yy.min()),361+int(xx.max()),301+int(yy.max())]
            rows.append(dict(n=name,path=str(path),w=640,h=720,gt=[['qr',box]]))
    (folder/'manifest.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    return rows


if __name__=='__main__':
    generate()
