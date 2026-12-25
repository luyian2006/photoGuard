"""One-to-one IoU>=.30 comparison, with duplicate and coverage accounting."""
import argparse
import csv
import json
from pathlib import Path


def overlap(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))


def area(a):
    return max(0,a[2]-a[0])*max(0,a[3]-a[1])


def iou(a,b):
    inter=overlap(a,b)
    return inter/max(1e-9,area(a)+area(b)-inter)


def metrics(record, category):
    gt=[b for c,b in record['gt'] if c==category]
    boxes=[r['bbox'] for r in record['regions'] if r['category']==category]
    matches=[]; used_gt=set(); used_boxes=set()
    for score,g,p in sorted(((iou(a,b),g,p) for g,a in enumerate(gt)
                            for p,b in enumerate(boxes)),reverse=True):
        if score>=.3 and g not in used_gt and p not in used_boxes:
            used_gt.add(g);used_boxes.add(p); matches.append((g,p))
    duplicates=sum(any(iou(b,a)>=.3 for a in gt) for p,b in enumerate(boxes) if p not in used_boxes)
    coverage=[overlap(gt[g],boxes[p])/area(gt[g]) for g,p in matches]
    return dict(gt=len(gt),predictions=len(boxes),tp=len(matches),fn=len(gt)-len(matches),
                fp=len(boxes)-len(matches)-duplicates,duplicates=duplicates,
                coverage_below_90=sum(c<.9 for c in coverage),
                coverage_100=sum(c>=.99999 for c in coverage))


def load(directory):
    return {p.stem:json.loads(p.read_text(encoding='utf-8')) for p in directory.glob('*.json')
            if 'regions' in json.loads(p.read_text(encoding='utf-8'))}


def totals(records):
    result={}
    for category in ('face','qr'):
        rows=[metrics(r,category) for r in records if not r['name'].startswith('R')]
        result[category]={key:sum(r[key] for r in rows) for key in rows[0]} if rows else {}
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=Path('outputs/c_feedback'))
    args=parser.parse_args()
    before=load(args.root/'baseline');after=load(args.root/'fixed')
    common=sorted(before.keys() & after.keys())
    comparison=dict(evidence='User supplied embedded JPEG thumbnails, not original files; feedback regression, not independent accuracy evaluation.',
        common_cases=common,before=totals([before[n] for n in common]),after=totals([after[n] for n in common]),
        final_all_cases=len(after),final_all_labeled=totals(list(after.values())))
    (args.root/'comparison.json').write_text(json.dumps(comparison,ensure_ascii=False,indent=2),encoding='utf-8')
    fields=['case','version','category','gt','predictions','tp','fn','fp','duplicates','coverage_below_90','coverage_100']
    with (args.root/'comparison.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=fields);writer.writeheader()
        for name in sorted(after):
            for version,records in [('before',before),('after',after)]:
                if name not in records or name.startswith('R'):continue
                for category in ('face','qr'):
                    writer.writerow(dict(case=name,version=version,category=category,**metrics(records[name],category)))
    lines=['# C 反馈回归结果','','证据为 HTML 内嵌 JPEG 缩略图；坐标按实际缩略图尺寸缩放。不是原文件验收，也不是独立测试集精度。',
           '',f'同图前后对照 {len(common)} 张；修复版已运行 {len(after)} 张。IoU ≥ 0.30，同类一对一匹配。',
           '','| 类别/版本 | GT | 命中 | 漏检 | 误检 | 重复 | 命中但覆盖不足90% |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for category in ('face','qr'):
        for version in ('before','after'):
            r=comparison[version][category]
            lines.append(f"| {category}/{version} | {r['gt']} | {r['tp']} | {r['fn']} | {r['fp']} | {r['duplicates']} | {r['coverage_below_90']} |")
    lines+=['','逐图数据见 comparison.csv，原始候选与来源在 baseline/ 和 fixed/。',
            '','实拍 R01–R05 没有逐目标 GT，仅列候选数量，不能按数量认定真实命中：',
            '','| 场景 | 人脸前→后 | 二维码前→后 |','|---|---:|---:|']
    for name in common:
        if name.startswith('R'):
            count=lambda record,c:sum(r['category']==c for r in record['regions'])
            lines.append(f"| {name} | {count(before[name],'face')} → {count(after[name],'face')} | {count(before[name],'qr')} → {count(after[name],'qr')} |")
    (args.root/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(comparison,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
