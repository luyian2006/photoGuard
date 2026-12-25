"""Write a shareable aggregate report from completed local verification outputs."""
import json
from pathlib import Path
import re


def refresh_coverage(root):
    # The final margin policy is pure geometry: reapply to the saved, unexpanded
    # candidates, without repeating model inference or using any GT coordinates.
    from algorithms.qr_detector import _cover_fragment
    from algorithms.regions import assign_ids
    from algorithms.deduplication import merge_duplicate_regions
    from algorithms.image_io import read_image,save_image
    from algorithms.visualization import draw_regions
    for path in (root/'fixed').glob('*.json'):
        record=json.loads(path.read_text(encoding='utf-8'))
        if 'regions' not in record:continue
        width,height=record['image']
        faces=[r for r in record['regions'] if r['category']=='face']
        codes=[dict(r,bbox=r['coverage_compensation']['original_bbox']) for r in record['regions'] if r['category']=='qr']
        codes=merge_duplicate_regions(codes,qr_structural_anchors=record['qr_diagnostics'].get('structural_anchor_boxes',[]))
        for region in codes:
            region['coverage_compensation']=dict(original_bbox=region['bbox'])
        record['regions']=faces+codes
        record['qr_diagnostics']['candidates_after_merge']=len(codes)
        for region in record['regions']:
            if region['category']!='qr':continue
            before=region['coverage_compensation']['original_bbox']
            trusted=any(s.get('method')=='opencv_structure' or
                        (s.get('source')=='full_image' and not s.get('contrast_enhanced') and s.get('rotation_degrees',0)==0)
                        for s in region.get('sources',[]))
            margin=.06 if trusted else .12
            region['bbox']=_cover_fragment(before,width,height,margin)
            region['coverage_compensation']=dict(original_bbox=before,policy='square-edge-hypotheses+margin',margin_ratio=margin)
        faces=[r for r in record['regions'] if r['category']=='face']
        codes=[r for r in record['regions'] if r['category']=='qr']
        record['regions']=assign_ids(faces,'F')+assign_ids(codes,'Q')
        record['coverage_recomputed_from_saved_candidates']=True
        path.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        if path.stem.startswith('R'):
            source=root/'evidence/scenes'/f'scene_{(int(path.stem[1:])-1)*5:02d}.jpg'
        else:
            source=root/'evidence/review'/f'{path.stem}_0.jpg'
        save_image(path.with_suffix('.png'),draw_regions(read_image(source),record['regions']))


def main():
    refresh_coverage(Path('outputs/c_feedback'))
    from tools.summarize_c_feedback import main as summarize
    summarize()
    root=Path('outputs/c_feedback')
    comparison=json.loads((root/'comparison.json').read_text(encoding='utf-8'))
    large=json.loads((root/'large_image.json').read_text(encoding='utf-8'))
    challenge=json.loads((root/'qr_challenge/report.json').read_text(encoding='utf-8'))
    tests=(root/'unit_tests.log').read_text(encoding='utf-8')
    count=re.search(r'Ran (\d+) tests',tests)
    passed=bool(count and tests.rstrip().endswith('OK'))
    result=dict(comparison=comparison,unit_tests=dict(count=int(count[1]) if count else None,passed=passed),
                large_image={k:v for k,v in large.items() if k!='regions'},
                qr_challenges=[{k:v for k,v in r.items() if k!='regions'} for r in challenge],
                validation_method='Full 62-image run, then full QR component retest and targeted face component retests; unchanged other-component results retained. Final group-envelope merging and margins reapplied to saved unexpanded candidates without GT or repeated inference.',
                models_changed=False,interfaces_changed=False)
    docs=Path('docs')
    (docs/'C_FEEDBACK_RESULTS_20261225.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['# C 反馈修复实测结果（2026-12-25）','',
           '基线为本机仓库 a8abc87 的原实现；测试输入为用户 HTML 内嵌 JPEG 缩略图。不是 C 原文件验收，也不是独立测试集精度。CSV 与 HTML 的参考目标数量一致：56 个人脸、30 个二维码，另有17个文本目标不在 A 本轮范围内。',
           '',f"完成 57 张标注缩略图及 5 张实拍预览。全量运行后，对二维码修正做全量组件重测，对暗光人脸调整做定向组件重测，保留另一组件此前的真实结果。最终组级合并与边距通过当前纯几何函数从保存的未扩张框重算，不使用 GT 决定输出框。按给定标注、同类 IoU≥.30 一对一匹配：",'',
           '| 标注回归 | GT | 命中 | 漏检 | 误检 | 重复框 | 覆盖不足90% | 完整覆盖参考框 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for c in ('face','qr'):
        r=comparison['final_all_labeled'][c]
        lines.append(f"| {c} | {r['gt']} | {r['tp']} | {r['fn']} | {r['fp']} | {r['duplicates']} | {r['coverage_below_90']} | {r['coverage_100']} |")
    lines+=['','人脸命中不代表框已覆盖整张脸；表中仍列出覆盖不足90%的情况。二维码扩大遮挡范围以优先避免残留，不能据此承诺其它图片零漏检。',
            '',f"以下为同图前后对照，共 {len(comparison['common_cases'])} 张（其中实拍没有逐目标 GT，不计入下表）：",'',
            '| 类别/版本 | GT | 命中 | 漏检 | 误检 | 重复框 | 覆盖不足90% |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for c in ('face','qr'):
        for version in ('before','after'):
            r=comparison[version][c]
            lines.append(f"| {c}/{version} | {r['gt']} | {r['tp']} | {r['fn']} | {r['fp']} | {r['duplicates']} | {r['coverage_below_90']} |")
    lines+=['','实拍仅列候选数量，必须人工核查，不能据数量宣称真实召回率：','',
            '| 场景 | 人脸前→后 | 二维码前→后 |','|---|---:|---:|']
    for n in ('R01','R02','R05'):
        before=json.loads((root/'baseline'/f'{n}.json').read_text(encoding='utf-8'))
        after=json.loads((root/'fixed'/f'{n}.json').read_text(encoding='utf-8'))
        number=lambda record,c:sum(r['category']==c for r in record['regions'])
        lines.append(f"| {n} | {number(before,'face')} → {number(after,'face')} | {number(before,'qr')} → {number(after,'qr')} |")
    lines+=['','验证：',
            f"- 单元/契约回归：{result['unit_tests']['count']} 项，{'通过' if passed else '未通过'}。涵盖旋转坐标、多人保护、碎片合并、来源顺序、全选脱敏覆盖、Mask 外像素不变、已识别的内存失败重试及无关错误传播。",
            f"- 真实模型大图：4096×3072（{large['input_megapixels']:.2f}MP），{'通过' if large['passed'] else '未通过'}；耗时 {large['seconds']} 秒，进程峰值工作集约 {large['peak_working_set_mb']:.0f} MiB。包含模型加载和整进程开销，不是增量模型内存。",
            '- 大图是由既有样例生成的测试输入，不是 C 的原始失败图；C 原文件、OCR、并发及导出阶段仍需复测。']
    for r in challenge:
        lines.append(f"- 二维码补充测试 {r['case']}：灰度范围 {r['intensity_range']}，检出 {r['qr']} 个候选。")
    lines+=['','复现命令与算法边界见 [修复说明](C_FEEDBACK_FIX_20261225.md)。',
            '逐图 JSON、预览、CSV 与日志保存在本机 `A/outputs/c_feedback/`；补丁只附聚合报告，不包含测试照片和权重。',
            '较严的小框过滤可能降低弱小脸召回；宽松的暗光确认仍可能有误报。遇到未覆盖区域应由 C 人工补框，不应只依赖候选数量判断隐私保护完成。']
    (docs/'C_FEEDBACK_RESULTS_20261225.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Wrote docs/C_FEEDBACK_RESULTS_20261225.md and .json')
    if not passed or not large['passed'] or not challenge[0]['qr']:
        raise SystemExit('Verification contains a failed required check')


if __name__=='__main__':
    main()
