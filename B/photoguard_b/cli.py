"""B-only CLI: image -> normalized pixels -> text regions, preview and run record."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import time

from PIL import Image, ImageDraw, ImageOps
import numpy as np
from .ocr import TextDetector
from .rules import RULE_VERSION


def run(input_path, output_dir, student_pattern=None):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=False)
    with Image.open(input_path) as raw:
        image = ImageOps.exif_transpose(raw).convert("RGB")
    original = np.asarray(image)[:, :, ::-1].copy()
    detector = TextDetector()
    start = time.perf_counter()
    regions = detector.detect(original,student_pattern=student_pattern)
    seconds = time.perf_counter()-start
    result = {"schema_version":1,"input":str(Path(input_path).resolve()),"image":{"width":image.width,"height":image.height},
              "coordinate_system":"EXIF-corrected original pixels; bbox [x1,y1,x2,y2)","regions":regions}
    (output/"detections.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    draw=ImageDraw.Draw(image)
    for r in regions:
        points=[tuple(p) for p in r["corners"]]
        color="red" if r["hits"] else "steelblue"
        draw.line(points+[points[0]],fill=color,width=3)
        draw.text(points[0],r["id"],fill=color)
    image.save(output/"preview.png")
    record={"rule_version":RULE_VERSION,"model_load_seconds":detector.load_seconds,"inference_seconds":seconds,
            "versions":{name:importlib.metadata.version(name) for name in ("paddlepaddle","paddleocr","numpy","Pillow","opencv-contrib-python")},
            "models":["PP-OCRv5_mobile_det","PP-OCRv5_mobile_rec"],"enable_mkldnn":False,"student_pattern":student_pattern,
            "text_regions":len(regions),"sensitive_candidates":sum(bool(r["hits"]) for r in regions)}
    (output/"run.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True,help="New output directory; refuses to overwrite")
    parser.add_argument("--student-pattern",default=None,help="Agreed regex; 学号 context required in same OCR line")
    args=parser.parse_args()
    try:
        result=run(args.input,args.output,args.student_pattern)
        print(f"Saved {len(result['regions'])} text regions to {args.output}")
    except (OSError,ValueError) as e:
        parser.exit(1,f"Error: {e}\n")


if __name__=="__main__":main()
