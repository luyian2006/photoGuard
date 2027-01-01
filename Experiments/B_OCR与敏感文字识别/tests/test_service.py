import io
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "PhotoGuard" / "B"))
from photoguard_b.service import TextService, InvalidImage


class ServiceTests(unittest.TestCase):
    def test_orientation_and_replaceable_classifier(self):
        image = Image.new("RGB", (40, 20), "red")
        exif = image.getexif()
        exif[274] = 6
        stream = io.BytesIO()
        image.save(stream, "JPEG", exif=exif)
        frames = []

        class Engine:
            def detect(self, bgr):
                frames.append(bgr)
                return [dict(id="T1", text="sample", category="text", hits=[], bbox=[1, 1, 18, 39])]

        service = TextService(Engine, lambda rows: [
            dict(rows[0], hits=[dict(category="email", reason="test")])])
        display = service.detect_for_c(stream.getvalue())["display"]
        self.assertEqual(display["image"], {"width": 20, "height": 40})
        self.assertEqual(display["detections"][0]["detectionType"], "电子邮箱")
        self.assertGreater(frames[0][0, 0, 2], 245)
        self.assertEqual(frames[0].dtype, np.uint8)
        with self.assertRaises(InvalidImage):
            service.detect_for_c(b"bad")
        self.assertEqual(len(frames), 1)
