"""Private pipe protocol: uint32 big-endian size + image, one UTF-8 JSON line back."""
import json
import os
import sys
from .service import InvalidImage
from .runtime import configured_service


def main():
    output = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)  # Keep native model diagnostics off the response pipe.
    service = configured_service()
    stream = sys.stdin.buffer
    while header := stream.read(4):
        size = int.from_bytes(header, "big")
        if len(header) != 4 or not 0 < size <= 16 * 1024**2:
            break
        payload = stream.read(size)
        if len(payload) != size:
            break
        try:
            response = service.detect_for_c(payload)["display"]
        except InvalidImage:
            response = {"error": "INVALID_IMAGE"}
        except (FileNotFoundError, ImportError):
            response = {"error": "MODEL_UNAVAILABLE"}
        except Exception:
            response = {"error": "OCR_FAILED"}
        output.write(json.dumps(response, allow_nan=False).encode() + b"\n")
        output.flush()


if __name__ == "__main__":
    main()
