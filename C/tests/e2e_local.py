"""Local end-to-end smoke test for a running C service with A and B ready."""
import json
import os
from pathlib import Path
import urllib.parse
import urllib.request

import cv2
import numpy as np


BASE = os.getenv("PHOTOGUARD_C_URL", "http://127.0.0.1:8000")
SAMPLE = Path(__file__).resolve().parents[2] / "B/examples/email.png"


def request(path, data=None, headers=None, method=None):
    req = urllib.request.Request(BASE + path, data=data, headers=headers or {}, method=method)
    return urllib.request.urlopen(req, timeout=190)


def main():
    assert json.load(request("/health"))["status"] == "ok"
    assert len(json.load(request("/api/mock/detections"))["detections"]) == 5
    source = SAMPLE.read_bytes()
    detected = json.load(request("/api/detect", source, {"Content-Type": "image/png"}))
    rows = detected["detections"]
    text = [row for row in rows if row["category"] == "text"]
    assert detected["source"] == "live"
    assert detected["text_detection"] == "ready" and text, detected["text_detection"]
    selected = text[0]
    query = urllib.parse.urlencode({"selected": selected["id"], "method": "solid", "strength": 60})
    with request("/api/redact?" + query, source,
                 {"Content-Type": "image/png", "X-Detection": detected["token"]}) as response:
        exported = response.read()
    before = cv2.imdecode(np.frombuffer(source, np.uint8), cv2.IMREAD_COLOR)
    after = cv2.imdecode(np.frombuffer(exported, np.uint8), cv2.IMREAD_COLOR)
    assert after.shape == before.shape and after.shape[:2] == (900, 1400)
    x, y, right, bottom = selected["bbox"]
    assert np.any(before[y:bottom, x:right] != after[y:bottom, x:right])
    outside = np.ones(before.shape[:2], dtype=bool)
    outside[y:bottom, x:right] = False
    assert np.array_equal(before[outside], after[outside])
    # The email fixture contains only text. A QR detection on it is a false positive.
    assert not any(row["category"] in {"face", "qr"} for row in rows)
    request("/api/detect", headers={"X-Detection": detected["token"]}, method="DELETE").close()
    mixed = SAMPLE.parents[2] / "A/examples/multi_small_edge_occluded.png"
    visual = json.load(request("/api/detect", mixed.read_bytes(), {"Content-Type": "image/png"}))
    assert visual["source"] == "live"
    assert {"face", "qr"} <= {r["category"] for r in visual["detections"]}
    request("/api/detect", headers={"X-Detection": visual["token"]}, method="DELETE").close()
    print(f"PASS: A/B live response, {len(rows)} regions, sensitive candidate, PNG and mask bounds verified")


if __name__ == "__main__":
    main()
