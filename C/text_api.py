"""C owns HTTP. B owns model imports and computation in a reusable child."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter()
LIMIT = 16 * 1024**2
ERRORS = {"INVALID_IMAGE": 400, "MODEL_UNAVAILABLE": 503, "OCR_FAILED": 502,
          "OCR_TIMEOUT": 504, "OCR_BUSY": 503, "IMAGE_TOO_LARGE": 413}


class Worker:
    def __init__(self):
        self.process = None
        self.lock = threading.Lock()

    def close(self):
        child, self.process = self.process, None
        if child:
            if child.poll() is None:
                child.kill()
            child.wait()
            child.stdin.close()
            child.stdout.close()

    def detect(self, image):
        with self.lock:
            if not self.process or self.process.poll() is not None:
                self.close()
                try:
                    self.process = subprocess.Popen(
                        [os.environ.get("PHOTOGUARD_B_PYTHON", sys.executable),
                         "-m", "photoguard_b.worker"],
                        cwd=Path(__file__).resolve().parents[1] / "B",
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        env={k: v for k, v in os.environ.items() if k not in ("PYTHONHOME", "PYTHONPATH")},
                    )
                except OSError:
                    return {"error": "MODEL_UNAVAILABLE"}
            child = self.process
            timer = threading.Timer(180, child.kill)
            timer.start()
            try:
                child.stdin.write(len(image).to_bytes(4, "big"))
                child.stdin.write(image)
                child.stdin.flush()
                result = json.loads(child.stdout.readline(8 * 1024**2))
                if result.get("error"):
                    self.close()
                return result
            except (OSError, ValueError):
                self.close()
                return {"error": "OCR_FAILED" if timer.is_alive() else "OCR_TIMEOUT"}
            finally:
                timer.cancel()


worker = Worker()
busy = asyncio.Lock()


@router.post("/api/v1/text/detections")
async def detect_text(request: Request):
    def reply(body):
        return JSONResponse(body, status_code=ERRORS.get(body.get("error"), 200),
                            headers={"Cache-Control": "no-store"})

    if busy.locked():
        return reply({"error": "OCR_BUSY"})
    async with busy:
        image = bytearray()
        async for part in request.stream():
            if len(image) + len(part) > LIMIT:
                return reply({"error": "IMAGE_TOO_LARGE"})
            image.extend(part)
        if not image:
            return reply({"error": "INVALID_IMAGE"})
        return reply(await asyncio.to_thread(worker.detect, image))
