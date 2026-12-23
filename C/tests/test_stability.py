import unittest
from unittest.mock import patch
from io import BytesIO

from fastapi import HTTPException
from PIL import Image
from starlette.requests import Request

from C import main, vision


def upload(data, headers=()):
    async def receive():
        return {"type": "http.request", "body": data, "more_body": False}
    return Request({"type": "http", "headers": headers}, receive)


class Stability(unittest.IsolatedAsyncioTestCase):
    async def test_busy_and_recovery(self):
        async with main.image_job(upload(b"a")), main.image_job(upload(b"b")):
            with self.assertRaises(HTTPException) as error:
                await main.detect(upload(b"c"))
            self.assertEqual(error.exception.status_code, 429)
        result = await main.detect(upload(vision.example_path("face").read_bytes()), "face")
        self.assertEqual(result["detections"][0]["id"], "F001")

    async def test_size_limits(self):
        with patch.object(main, "MAX_BYTES", 8):
            for request in (upload(b"123456789"), upload(b"", [(b"content-length", b"9")])):
                with self.assertRaises(HTTPException) as error:
                    async with main.image_job(request):
                        self.fail("oversize accepted")
                self.assertEqual(error.exception.status_code, 413)
            async with main.image_job(upload(b"12345678")) as data:
                self.assertEqual(data, b"12345678")
        buffer = BytesIO()
        Image.new("1", (6000, 4001)).save(buffer, format="PNG")
        with self.assertRaises(HTTPException) as error:
            vision.decode(buffer.getvalue())
        self.assertEqual(error.exception.status_code, 413)

    def test_record_limits(self):
        data = vision.example_path("blank").read_bytes()
        with patch.object(vision, "_records", {}), patch.object(vision, "time") as clock:
            clock.monotonic.return_value = 1
            tokens = [vision.detect(data, "blank")[0] for _ in range(65)]
            self.assertEqual(len(vision._records), 64)
            self.assertNotIn(tokens[0], vision._records)
            clock.monotonic.return_value = 902
            with self.assertRaises(HTTPException) as error:
                vision.render(data, tokens[-1], ["Q001"], "solid", 60)
            self.assertEqual(error.exception.status_code, 409)
            self.assertFalse(vision._records)
