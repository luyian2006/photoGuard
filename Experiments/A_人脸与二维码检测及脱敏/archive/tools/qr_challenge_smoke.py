"""Actual low-contrast and legacy failure checks using existing local examples."""
import json
from pathlib import Path


def main():
    from tools.low_cpu import limit_process
    limit_process()
    import numpy as np
    from algorithms.image_io import read_image,save_image
    from algorithms.qr_detector import detect_qr_codes
    from algorithms.regions import assign_ids
    from algorithms.visualization import draw_regions
    output=Path('outputs/c_feedback/qr_challenge')
    output.mkdir(parents=True,exist_ok=True)
    original=read_image('examples/qr.png')
    low=np.rint(120+original.astype(np.float32)*.08).astype(np.uint8)
    cases=[('low_contrast_20_levels',low),
           ('legacy_fullframe',read_image('examples/qr_fullframe_failure.png'))]
    report=[]
    for name,image in cases:
        diagnostics={}
        regions=detect_qr_codes(image,diagnostics)
        row=dict(case=name,shape=list(image.shape),intensity_range=[int(image.min()),int(image.max())],
                 qr=len(regions),regions=regions,diagnostics=diagnostics)
        report.append(row)
        save_image(output/f'{name}.png',draw_regions(image,assign_ids(regions,'Q')))
        print(name,'QR',len(regions),flush=True)
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    if not report[0]['qr']:
        raise SystemExit('Low-contrast QR not detected')


if __name__=='__main__':
    main()
