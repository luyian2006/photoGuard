"""Run B's configured service on the same corrected pixels as A, without sharing dependencies."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor


def create_service(root, service):
    local = Path(__file__).parent / "outputs/b-env/Scripts/python.exe"
    python = os.getenv("PHOTOGUARD_B_PYTHON") or (local if local.is_file() else None)
    return ChildService(python, root) if python else service()


class ChildService:
    """Caller serializes requests. A failed worker is replaced on the next image."""
    process = None

    def __init__(self, python, root):
        self.command = [str(python), "-B", str(Path(__file__).resolve()), str(root)]

    def close(self):
        child, self.process = self.process, None
        if child:
            child.kill()
            child.wait()
            child.stdin.close()
            child.stdout.close()

    @staticmethod
    def exchange(child, image):
        child.stdin.write(struct.pack(">II", *image.shape[:2]))
        child.stdin.write(memoryview(image).cast("B"))
        child.stdin.flush()
        return json.loads(child.stdout.readline())

    def detect_bgr(self, image):
        if self.process is None:
            self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        with ThreadPoolExecutor(1) as pool:
            try:
                result = pool.submit(self.exchange, self.process, image).result(timeout=180)
            except Exception:
                self.close()
                raise
        if result.get("error"):
            self.close()
            if result["error"] == "unavailable":
                raise FileNotFoundError("OCR runtime unavailable")
            raise RuntimeError("OCR failed")
        return result


def serve():
    # Paddle creates ~/.cache/paddle at import time, even for local models.
    if os.name == "nt":
        cache = Path(__file__).resolve().parent / "outputs/ocr-profile"
        cache.mkdir(parents=True, exist_ok=True)
        os.environ["USERPROFILE"] = str(cache)
    output = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.path.insert(0, sys.argv[1])
    from photoguard_b.runtime import configured_service
    service = configured_service(with_strength=True)
    stream = sys.stdin.buffer
    while header := stream.read(8):
        h, w = struct.unpack(">II", header)
        if not 0 < h * w <= 24_000_000:
            break
        pixels = stream.read(h * w * 3)
        try:
            import numpy as np
            result = service.detect_bgr(np.frombuffer(pixels, np.uint8).reshape(h, w, 3))
            # Only return sensitive rows. Keep the count to distinguish ordinary text.
            ids = {row["id"] for row in result["display"]["detections"]}
            result["has_text"] = bool(result["regions"])
            result["regions"] = [r for r in result["regions"] if r["id"] in ids]
        except (ImportError, FileNotFoundError):
            result = {"error": "unavailable"}
        except Exception:
            result = {"error": "failed"}
        del pixels
        output.write(json.dumps(result, allow_nan=False).encode() + b"\n")
        output.flush()
        del result


if __name__ == "__main__":
    serve()
