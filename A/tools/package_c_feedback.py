"""Create an explicit-file local patch archive; no images, weights or uploads."""
import hashlib
import json
from pathlib import Path
import zipfile


def main():
    root=Path(__file__).resolve().parents[1]
    files=['API.md','README.md','demo.py',
           'algorithms/face_detector.py','algorithms/qr_detector.py',
           'algorithms/deduplication.py','algorithms/inference_limits.py',
           'tests/test_rotation.py','tests/test_c_feedback.py',
           'tools/extract_c_evidence.py','tools/c_feedback_regression.py',
           'tools/summarize_c_feedback.py','tools/large_image_smoke.py',
           'tools/qr_challenge_smoke.py','tools/write_c_feedback_report.py','tools/package_c_feedback.py',
           'docs/C_FEEDBACK_FIX_20261225.md','docs/C_FEEDBACK_RESULTS_20261225.md',
           'docs/C_FEEDBACK_RESULTS_20261225.json']
    missing=[name for name in files if not (root/name).is_file()]
    if missing:raise SystemExit(f'Missing patch files: {missing}')
    manifest={f'A/{name}':hashlib.sha256((root/name).read_bytes()).hexdigest() for name in files}
    target=root.parent/'PhotoGuard_C_retest_patch_20261225.zip'
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for name in files:
            archive.write(root/name,f'A/{name}')
        archive.writestr('PATCH_SHA256.json',json.dumps(manifest,indent=2)+'\n')
        archive.writestr('README_C_RETEST.txt',
            'PhotoGuard C retest patch, 2026-12-25\n\n'
            'Extract over the existing repository root so files land in A/.\n'
            'Keep the existing weights, dependencies and B/C code. Restart the A caller.\n'
            'Interfaces and required Region fields remain compatible.\n'
            'See A/docs/C_FEEDBACK_FIX_20261225.md for commands and limitations.\n'
            'See A/docs/C_FEEDBACK_RESULTS_20261225.md for actual test results.\n'
            'The evidence uses embedded thumbnails, not C original image files.\n'
            'No test photos, weights, environment, Git files or uploads are included.\n')
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:raise SystemExit('Archive integrity failure')
        for name,digest in manifest.items():
            if hashlib.sha256(archive.read(name)).hexdigest()!=digest:
                raise SystemExit(f'Archive hash mismatch: {name}')
    print(json.dumps(dict(path=str(target),files=len(files),bytes=target.stat().st_size,
                          verified=True),ensure_ascii=False))


if __name__=='__main__':
    main()
