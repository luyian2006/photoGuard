"""From A/: python -m examples.minimal (no CLI dependency)."""
import json
from pathlib import Path
from algorithms.image_io import read_image,save_image,save_mask
from algorithms.face_detector import detect_faces
from algorithms.qr_detector import detect_qr_codes
from algorithms.regions import assign_ids
from algorithms.masks import build_mask
from algorithms.redaction import redact
from algorithms.model_config import model_path
def main():
    image=read_image('examples/mixed.png')
    faces=assign_ids(detect_faces(image,model_path('yunet')),'F')
    codes=assign_ids(detect_qr_codes(image),'Q')
    regions=faces+codes
    mask=build_mask(image.shape,regions,[r['id'] for r in regions])
    save_image('outputs/minimal/redacted.png',redact(image,mask,'solid'))
    save_mask('outputs/minimal/mask.png',mask)
    print(json.dumps(regions,allow_nan=False))
if __name__=='__main__':main()
