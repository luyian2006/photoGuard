"""One explicit, hash-pinned I/O-only migration; no general mismatch override."""
import hashlib,json
from pathlib import Path
BASE=Path(__file__).parent
CERT=BASE/'io_repair_20261209'/'compatibility.json'
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def approved(old,new):
    c=json.loads(CERT.read_text(encoding='utf-8'))
    assert c['status']=='PASS_IO_ONLY'
    assert old==c['old_fingerprints'] and new==c['new_fingerprints'],'Unapproved fingerprint change'
    for rel,h in c['new_fingerprints'].items():assert digest(BASE.parents[1]/rel)==h
    return c
def check_gate(old,new):
    if old!=new:approved(old,new)
def check_identity(old,new,checkpoint=None):
    if old==new:return
    assert {k:v for k,v in old.items() if k!='fingerprints'}=={k:v for k,v in new.items() if k!='fingerprints'},'Experiment identity changed'
    c=approved(old['fingerprints'],new['fingerprints'])
    assert checkpoint is not None,'Completed legacy run requires separate review'
    assert str(Path(checkpoint).resolve())==c['checkpoint_path'] and digest(checkpoint)==c['checkpoint_sha256'],'Only the audited checkpoint may cross this migration'
