from io import BytesIO
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from PIL import Image

from C import vision


class Privacy(unittest.TestCase):
    def test_export_metadata(self):
        tags = Image.Exif()
        tags[274] = 6
        tags[315] = "Synthetic author"
        tags[34853] = {1: "N", 2: (1, 2, 3), 3: "E", 4: (4, 5, 6)}
        buffer = BytesIO()
        Image.new("RGB", (160, 100), "white").save(buffer, "JPEG", exif=tags)
        body = buffer.getvalue()
        self.assertIn(2, Image.open(BytesIO(body)).getexif().get_ifd(34853))
        regions = [dict(category="face", bbox=[5, 5, 30, 30], id="F001")]
        with patch.object(vision, "infer", return_value=regions):
            token, size, _ = vision.detect(body)
        self.addCleanup(vision.discard, token)
        self.assertEqual(size, {"width": 100, "height": 160})
        for method in ("solid", "blur", "mosaic"):
            png = vision.render(body, token, ["F001"], method, 60)
            with Image.open(BytesIO(png)) as output:
                self.assertEqual(output.size, (100, 160))
                self.assertFalse(output.getexif())
                self.assertFalse(output.info)
                self.assertNotIn(b"Synthetic author", png)

    def test_release_is_independent_and_idempotent(self):
        body = vision.example_path("face").read_bytes()
        with patch.object(vision, "_records", {}), patch.object(vision, "time") as clock:
            clock.monotonic.return_value = 0
            a, b = [vision.detect(body, "face")[0] for _ in range(2)]
            vision.discard(a)
            vision.discard(a)
            with self.assertRaises(HTTPException) as error:
                vision.render(body, a, ["F001"], "solid", 60)
            self.assertEqual(error.exception.status_code, 409)
            self.assertTrue(vision.render(body, b, ["F001"], "solid", 60))
            clock.monotonic.return_value = 901
            vision.sweep()
            self.assertFalse(vision._records)
