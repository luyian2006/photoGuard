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
    parser.add_argument("--ner-dir", type=Path, help="Local folder with the three flattened NER files")
    parser.add_argument("--base-only", action="store_true", help="Verify only the 017 base assets")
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
    if not args.base_only:
        prepare_ner(args.ner_dir, args.download)
    print("All model hashes verified.")


def prepare_ner(source, download):
    revision = "263e82c06569c8c2ac46238a7ae5107598934234"
    base = f"https://huggingface.co/Xenova/bert-base-multilingual-cased-ner-hrl/resolve/{revision}/"
    manifest = json.loads((ROOT / "photoguard_b/review035/ner.json").read_bytes())
    folder = ROOT / "pretrained/ner035"
    folder.mkdir(parents=True, exist_ok=True)

    def valid(path, digest):
        if not path.is_file():
            return False
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest() == digest

    for name, digest in manifest.items():
        dest = folder / name
        if valid(dest, digest):
            continue
        part = dest.with_suffix(dest.suffix + ".part")
        if source:
            shutil.copyfile(source / name, part)
        elif download:
            url = base + ("onnx/" if name.endswith(".onnx") else "") + name
            with urllib.request.urlopen(url, timeout=120) as response, part.open("wb") as out:
                shutil.copyfileobj(response, out)
        else:
            raise SystemExit("Multilingual NER files missing or invalid. Use --download or --ner-dir DIR.")
        if not valid(part, digest):
            raise SystemExit(f"Unexpected NER file digest for {name}")
        part.replace(dest)


if __name__ == "__main__":
    main()
