"""Install verified models from a local directory or the recorded model-card source."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, help="Directory containing both model folders")
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "models-manifest.json").read_text(encoding="utf-8"))
    classifier = manifest["classifier"]
    bundled = ROOT / "pretrained" / classifier["path"]
    if not bundled.is_file() or hashlib.sha256(bundled.read_bytes()).hexdigest() != classifier["sha256"]:
        raise SystemExit("Restore B/pretrained/linear-009.json.gz from this Git revision")
    for entry in manifest["files"]:
        target = ROOT / "pretrained" / entry["path"]
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == entry["sha256"]:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".part")
        if args.source_dir:
            shutil.copyfile(args.source_dir / entry["path"], temporary)
        elif args.download:
            with urllib.request.urlopen(entry["url"], timeout=60) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
        else:
            raise SystemExit("Missing/mismatched model; pass --source-dir or --download")
        if hashlib.sha256(temporary.read_bytes()).hexdigest() != entry["sha256"]:
            raise SystemExit(f"Model hash mismatch: {entry['path']}; pinned revision must be reviewed")
        temporary.replace(target)
    print("All model hashes verified.")


if __name__ == "__main__":
    main()
