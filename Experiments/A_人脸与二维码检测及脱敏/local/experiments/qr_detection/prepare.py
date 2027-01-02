"""Build and verify the frozen ZVZ-only YOLO dataset."""

import argparse
from collections import Counter
from hashlib import file_digest, sha256
import json
import math
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET

from PIL import Image


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DATASETS = PROJECT / "datasets"
SOURCE = DATASETS / "raw/zvz/extracted/ZVZ-real-512"
PREPARED = HERE / "data/zvz_real_512_v1"
EXPECTED = {"train": (607, 97, 510), "val": (313, 49, 274)}
SMALL_EDGE = 32


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def dataset_yaml(root):
    return f"path: {json.dumps(root.as_posix(), ensure_ascii=False)}\ntrain: images/train\nval: images/val\nnames:\n  0: QRCode\n"


def label_line(box, width, height):
    x0, y0, x1, y1 = box
    return "0 {:.10f} {:.10f} {:.10f} {:.10f}\n".format(
        (x0 + x1) / (2 * width), (y0 + y1) / (2 * height), (x1 - x0) / width, (y1 - y0) / height
    )


def verified_targets(record, xml_path, width, height):
    raw = list(ET.parse(xml_path).getroot().iter("Barcode"))
    manifest = record["objects"]
    require([x.get("Type") for x in raw] == [x["class_name"] for x in manifest],
            f"XML and manifest object types disagree: {xml_path}")
    targets, payloads = [], set()
    for index, (obj, item) in enumerate(zip(raw, manifest)):
        if obj.get("Type") != "QRCode":
            continue
        points = [(float(p.get("X")), float(p.get("Y"))) for p in obj.findall("Polygon/Points/Point")]
        require(len(points) == 4 and len(set(points)) == 4 and all(
            math.isfinite(x) and math.isfinite(y) and 0 <= x <= width and 0 <= y <= height
            for x, y in points
        ), f"Invalid QR polygon: {xml_path}, object {index}")
        edges = [(q[0]-p[0], q[1]-p[1]) for p, q in zip(points, points[1:] + points[:1])]
        crosses = [a[0]*b[1] - a[1]*b[0] for a, b in zip(edges, edges[1:] + edges[:1])]
        require(all(c > 0 for c in crosses) or all(c < 0 for c in crosses),
                f"Non-convex or degenerate QR polygon: {xml_path}, object {index}")
        xs, ys = zip(*points)
        box = [min(xs), min(ys), max(xs), max(ys)]
        require(item["raw_index"] == index and not item["ignore"] and not item["outside_image"]
                and [list(p) for p in points] == item["polygon_xy"]
                and box == item["bbox_xyxy_from_polygon"] and obj.findtext("Value") == item["raw_value"],
                f"QR geometry or payload differs from the manifest: {xml_path}, object {index}")
        payload = obj.findtext("Value")
        if payload:
            payloads.add(sha256(payload.encode("utf-8")).hexdigest())
        targets.append({"xyxy": box, "shortest_edge_px": min(math.hypot(*edge) for edge in edges)})
    return targets, payloads


def export_split(split, input_path, root):
    rows, hashes = [], set()
    records = [json.loads(line) for line in input_path.read_text(encoding="utf-8").splitlines()]
    for subdir in ("images", "labels"):
        (root / subdir / split).mkdir(parents=True)
    for i, rec in enumerate(records, 1):
        original = (DATASETS / rec["path"]).resolve(strict=True)
        xml = (DATASETS / rec["annotation_path"]).resolve(strict=True)
        require(rec["dataset"] == "zvz" and rec["split"] == split and rec["included"]
                and rec["release_allowed"] and original.parent == SOURCE / "Image"
                and xml == SOURCE / "Markup" / (original.stem + ".xml")
                and rec["annotation_status"] == "present" and rec["coordinate_frame"] == "stored_pixels_without_exif_transpose"
                and rec["group_id"] and rec["source_group"], f"Unexpected manifest row: {rec['id']}")
        require(digest(original) == rec["image"]["sha256"], f"Source file changed: {original}")
        with Image.open(original) as image:
            w, h = image.size
            require(image.getexif().get(274, 1) == 1 and getattr(image, "n_frames", 1) == 1,
                    f"Unsupported orientation or frame count: {original}")
            require((w, h) == (rec["image"]["width"], rec["image"]["height"]), f"Source size changed: {original}")
            rgb = image.convert("RGB")
        pixel = sha256(f"{w},{h}:".encode() + rgb.tobytes()).hexdigest()
        require(pixel == rec["image"]["pixel_sha256"], f"Decoded source pixels changed: {original}")
        targets, payloads = verified_targets(rec, xml, w, h)
        hashes.update(payloads)
        name = f"zvz_{split}_{i:04}"
        image_file = root / "images" / split / (name + ".png")
        label_file = root / "labels" / split / (name + ".txt")
        rgb.save(image_file, compress_level=2)
        label_file.write_text("".join(label_line(t["xyxy"], w, h) for t in targets), encoding="ascii")
        rows.append({
            "id": rec["id"], "source": rec["path"], "annotation": rec["annotation_path"],
            "source_file_sha256": rec["image"]["sha256"], "source_group": rec["source_group"],
            "group_id": rec["group_id"], "pixel_sha256": pixel, "phash": rec["image"]["phash"],
            "image": image_file.relative_to(root).as_posix(), "label": label_file.relative_to(root).as_posix(),
            "image_sha256": digest(image_file), "label_sha256": digest(label_file),
            "width": w, "height": h, "targets": targets,
        })
    return rows, hashes


def verify(root=PREPARED, *, yaml_root=None):
    """Validate the actual exported files before training or evaluation."""
    index = json.loads((root / "index.json").read_text(encoding="utf-8"))
    require((root / "dataset.yaml").read_text(encoding="utf-8") == dataset_yaml(yaml_root or root),
            "Dataset YAML differs from the frozen config. Rebuild at its new path if moved.")
    for split, counts in EXPECTED.items():
        source = DATASETS / "processed" / f"qr_{split}.jsonl"
        require(digest(source) == index["manifests"][split], f"Source manifest has changed: {source}")
        rows = index["splits"][split]
        actual = len(rows), sum(len(r["targets"]) for r in rows), sum(not r["targets"] for r in rows)
        require(actual == counts, f"{split}: expected {counts}, got {actual}")
        for field, extension in (("image", "png"), ("label", "txt")):
            directory = root / f"{field}s" / split
            expected_files = {root / r[field] for r in rows}
            require(len(expected_files) == len(rows) and expected_files == set(directory.glob(f"*.{extension}")),
                    f"{split} {field} files do not match the index")
        for row in rows:
            image_file, label_file = (root / row[k] for k in ("image", "label"))
            require(image_file.stem == label_file.stem and digest(image_file) == row["image_sha256"]
                    and digest(label_file) == row["label_sha256"], f"Prepared pair failed its digest: {image_file}")
            lines = label_file.read_text(encoding="ascii").splitlines()
            require(len(lines) == len(row["targets"]), f"Unexpected labels: {label_file}")
            for line, target in zip(lines, row["targets"]):
                cls, *coords = line.split()
                x, y, w, h = map(float, coords)
                require(cls == "0" and w > 0 and h > 0 and x-w/2 >= -1e-9 and y-h/2 >= -1e-9
                        and x+w/2 <= 1+1e-9 and y+h/2 <= 1+1e-9
                        and line + "\n" == label_line(target["xyxy"], row["width"], row["height"]),
                        f"Illegal normalized rectangle: {label_file}")
    return index


def build():
    require(not PREPARED.exists(), f"Prepared data already exists: {PREPARED}. Use --check.")
    PREPARED.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".zvz_build_", dir=PREPARED.parent) as work:
        staging = Path(work) / "dataset"
        index = {"splits": {}, "manifests": {}, "small_edge_px": SMALL_EDGE}
        payloads = {}
        for s in EXPECTED:
            path = DATASETS / "processed" / f"qr_{s}.jsonl"
            index["manifests"][s] = digest(path)
            index["splits"][s], payloads[s] = export_split(s, path, staging)
        train, val = (index["splits"][s] for s in EXPECTED)
        for key in ("id", "source", "annotation", "source_file_sha256", "pixel_sha256", "source_group", "group_id"):
            a, b = ({r[key] for r in group} for group in (train, val))
            require(a.isdisjoint(b), f"Cross-split overlap in {key}")
            if key not in {"source_group", "group_id"}:
                require(len(a) == len(train) and len(b) == len(val), f"Duplicate {key}")
        require(payloads["train"].isdisjoint(payloads["val"]), "Cross-split QR payload overlap")
        phash_candidates = [
            (a["id"], b["id"]) for a in train for b in val
            if (int(a["phash"], 16) ^ int(b["phash"], 16)).bit_count() <= 7
        ]
        require(not phash_candidates, f"Unexpected cross-split pHash candidates: {phash_candidates[:8]}")
        index["cross_split_pairs"] = len(train) * len(val)
        index["cross_split_near_candidates_at_7"] = len(phash_candidates)
        index["summary"] = {
            s: dict(images=len(rows), qr=sum(len(r["targets"]) for r in rows),
                    negatives=sum(not r["targets"] for r in rows),
                    small=sum(t["shortest_edge_px"] < SMALL_EDGE for r in rows for t in r["targets"]),
                    source_formats=dict(Counter(Path(r["source"]).suffix for r in rows)))
            for s, rows in index["splits"].items()
        }
        (staging / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (staging / "dataset.yaml").write_text(dataset_yaml(PREPARED), encoding="utf-8")
        verify(staging, yaml_root=PREPARED)
        staging.rename(PREPARED)
    return index


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the existing export without writing files")
    args = parser.parse_args()
    print(json.dumps((verify() if args.check else build())["summary"], indent=2))
