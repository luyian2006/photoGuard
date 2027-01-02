"""Manual full-dev entry. Cache immutable provenance checks once per ID set.

Prediction/evaluation implementation remains the frozen, confirmation-tested runner.
This removes repeated reads/hashes of the same model/manifest for each cache lookup.
"""
import json
import sys
from pathlib import Path
import f7
import f7_threshold_analysis as ta
import f7_threshold_run as runner

original_identity=runner.identity
identity_cache={}


def cached_identity(rr,plan):
    key=(tuple(r['id'] for r in rr),json.dumps(plan,sort_keys=True))
    if key not in identity_cache:identity_cache[key]=original_identity(rr,plan)
    return identity_cache[key]


def main():
    if len(sys.argv)>1 and sys.argv[1] in ['Run','Resume']:
        sources=f7.read_json(ta.OUT/'full_cache_receipt.json')
        for item in sources['files']:
            assert f7.f6.sha(f7.ROOT/item['path'])==item['sha256'],'Frozen source cache changed: '+item['path']
        assert not f7.lock_is_held(ta.OUT/'confirm48/evaluation.lock'),'Confirmation cache still in use'
        folder=ta.OUT/'full';folder.mkdir(parents=True,exist_ok=True)
        receipt=folder/'entrypoint.json';record=dict(path=str(Path(__file__)),sha256=f7.f6.sha(Path(__file__)),
            cache_receipt_sha256=f7.f6.sha(ta.OUT/'full_cache_receipt.json'),
            behavior='Memoized immutable identity checks, unchanged detector/evaluator; no inference triggered by import')
        if receipt.exists():assert f7.read_json(receipt)==record,'Entrypoint changed; refusing mixed full run'
        else:f7.write_json(receipt,record)
    runner.identity=cached_identity
    runner.main()


if __name__=='__main__':main()
