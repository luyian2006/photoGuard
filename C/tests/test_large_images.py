"""Regression checks for reduced inference and original-resolution redaction."""
import asyncio
import unittest
from io import BytesIO
from unittest.mock import patch

from fastapi import HTTPException
import numpy as np
from PIL import Image

from C import main, vision


class LargeImages(unittest.TestCase):
    def test_exif_mapping_and_preservation(self):
        tags = Image.Exif()
        tags[274] = 6
        buf = BytesIO()
        Image.new("RGB", (3001, 2003), (55, 91, 130)).save(buf, "JPEG", exif=tags)
        body = buf.getvalue()
        text = dict(id="T1", category="text", bbox=[1, 1, 100, 100])
        qr = dict(id="Q1", category="qr", bbox=[1500, 2300, 1900, 2800])
        with patch.object(vision, "infer", return_value=[qr]) as a, \
                patch.object(vision, "_detect_text", return_value=([text], "ready")) as b:
            token, size, regions = vision.detect(body)
            self.addCleanup(vision.discard, token)
            self.assertEqual(a.call_args.args[0].shape[:2], (3001, 2003))
            self.assertEqual(regions[0], qr)
            preview = b.call_args.args[0]
            h, w = preview.shape[:2]
            self.assertEqual(h, vision.MAX_DETECT_EDGE)
            self.assertLess(w, h)
        self.assertEqual(size, {"width": 2003, "height": 3001})
        expected = vision.read_image(BytesIO(body))
        right = int(np.ceil(100 * 2003 / w))
        bottom = int(np.ceil(100 * 3001 / h))
        self.assertEqual(regions[1]["bbox"], [2003 // w, 3001 // h, right, bottom])
        expected[3001 // h:bottom, 2003 // w:right] = 0
        png = vision.render(body, token, ["T1"], "solid", 60)
        np.testing.assert_array_equal(vision.decode(png), expected)

    def test_right_bottom_edges_and_corners(self):
        row = dict(category="qr", bbox=[80, 40, 100, 50],
                   corners=[[80, 40], [100, 40], [100, 50], [80, 50]])
        restored, = vision.restore_regions([row], (50, 100, 3), 303, 151)
        self.assertEqual(restored["bbox"], [242, 120, 303, 151])
        self.assertEqual(restored["corners"][2], [303, 151])


class ComputeQueue(unittest.IsolatedAsyncioTestCase):
    async def test_serial_and_recovery(self):
        def fail():
            raise MemoryError

        with patch.object(main, "_compute", asyncio.Lock()):
            with self.assertRaises(HTTPException) as error:
                await main.compute(fail)
            self.assertEqual(error.exception.status_code, 503)
            with patch.object(main, "run_in_threadpool") as run:
                async def work(value):
                    await asyncio.sleep(0)
                    self.assertEqual(run.await_count, value)
                    return value
                run.side_effect = work
                self.assertEqual(await asyncio.gather(main.compute(1), main.compute(2)), [1, 2])
