import hashlib, json, os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MANIFEST=json.loads((ROOT/'models/manifest.json').read_text(encoding='utf-8'))
def model_path(key, explicit=None):
    path=Path(explicit or os.environ.get('PHOTOGUARD_'+key.upper()+'_MODEL',ROOT/'models'/MANIFEST[key]['file'])).expanduser().resolve()
    if not path.is_file(): raise FileNotFoundError(f'{key} model missing: {path}; set PHOTOGUARD_{key.upper()}_MODEL; see models/README.md')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=MANIFEST[key]['sha256']: raise ValueError(f'{key} SHA256 mismatch: {path}')
    return path
def validate_image(image):
    import numpy as np
    if not isinstance(image,np.ndarray) or image.dtype!=np.uint8 or image.ndim!=3 or image.shape[2]!=3 or min(image.shape[:2])<1: raise ValueError('Expected nonempty uint8 BGR (H,W,3)')
