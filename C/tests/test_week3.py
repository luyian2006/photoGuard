"""Run from repository root with python -m unittest discover -s C/tests."""
import json
import unittest
from io import BytesIO
from unittest.mock import patch

import numpy as np
from PIL import Image
from fastapi import HTTPException

from C import vision
from C.main import display_regions, mock_detections


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class WeekThree(unittest.TestCase):
    def test_replay(self):
        for name in sorted(vision.NAMES):
            with self.subTest(name=name):
                folder = vision.EXAMPLES / "expected" / name
                data = vision.example_path(name).read_bytes()
                token, image, regions = vision.detect(data, name)
                expected = load(folder / "C_display.json")
                self.assertEqual(display_regions(regions), expected["detections"])
                for key in image:
                    self.assertEqual(image[key], expected["image"][key])
                original = vision.decode(data)
                for selection in ("partial", "all"):
                    ids = load(folder / f"{selection}_selection.json")["selected_ids"]
                    if not ids:
                        with self.assertRaises(HTTPException):
                            vision.render(data, token, [], "solid", 60)
                        continue
                    outside = np.array(Image.open(folder / f"{selection}_mask.png")) == 0
                    for method in ("solid", "mosaic", "blur"):
                        png = vision.render(data, token, ids, method, 60)
                        actual = vision.decode(png)
                        reference = vision.read_image(folder / f"{selection}_{method}.png")
                        np.testing.assert_array_equal(actual, reference)
                        np.testing.assert_array_equal(actual[outside], original[outside])
                        with Image.open(BytesIO(png)) as exported:
                            self.assertEqual(exported.format, "PNG")
                            self.assertFalse(exported.getexif())

    def test_isolation(self):
        data = vision.example_path("mixed").read_bytes()
        other = vision.example_path("qr").read_bytes()
        token, _, regions = vision.detect(data, "mixed")
        for body, key, ids in [(other, token, ["F001"]), (data, "expired", ["F001"]),
                               (data, token, ["X001"])]:
            with self.assertRaises(HTTPException):
                vision.render(body, key, ids, "solid", 60)
        with self.assertRaises(HTTPException):
            vision.detect(other, "mixed")
        with self.assertRaises(HTTPException):
            vision.detect(b"damaged")
        with patch.object(vision, "model_path", side_effect=FileNotFoundError):
            with self.assertRaises(HTTPException) as error:
                vision.detect(data)
            self.assertEqual(error.exception.status_code, 503)
        self.assertTrue(regions[1]["sources"])
        self.assertNotIn("sources", display_regions(regions)[1])
        self.assertNotIn("corners", display_regions(regions)[1])
        self.assertEqual(len(mock_detections()["detections"]), 5)

    def test_single_overlapping_qr(self):
        body = vision.example_path("mixed").read_bytes()
        token, _, regions = vision.detect(body, "mixed")
        self.addCleanup(vision.discard, token)
        selected = next(r for r in regions if r["id"] == "Q001")
        original = vision.decode(body)
        core = vision.region_mask(original.shape, selected) != 0
        others = np.zeros(core.shape, bool)
        for region in regions:
            if region["id"] != "Q001":
                others |= vision.region_mask(original.shape, region) != 0
        self.assertTrue((core & others).any())
        for method in ("solid", "mosaic", "blur"):
            result = vision.decode(vision.render(body, token, ["Q001"], method, 60))
            np.testing.assert_array_equal(result[others & ~core], original[others & ~core])
            if method == "solid":
                self.assertFalse(result[core].any())

    def test_partial_selection_across_categories(self):
        body = BytesIO()
        Image.new("RGB", (70, 50), "white").save(body, "PNG")
        regions = [dict(id="F001", category="face", bbox=[10, 10, 30, 30]),
                   dict(id="T001", category="text", bbox=[20, 10, 40, 30]),
                   dict(id="T002", category="text", bbox=[30, 10, 50, 30])]
        with patch.object(vision, "infer", return_value=regions):
            token, _, _ = vision.detect(body.getvalue())
        self.addCleanup(vision.discard, token)
        manual = json.dumps([["M001", 20, 10, 40, 30]])
        for key, left in [("F001", 10), ("T001", 20), ("T002", 30), ("M001", 20)]:
            with self.subTest(key=key):
                png = vision.render(body.getvalue(), token, [key], "solid", 60, manual)
                image = vision.decode(png)
                self.assertFalse(image[10:30, left:left+20].any())
                self.assertTrue((image[10:30, left+20:50] == 255).all())
                self.assertTrue((image[10:30, 10:left] == 255).all())

    def test_synthetic_processing(self):
        # Four placements, three sizes and two orientations. Known boxes only.
        from A.algorithms.masks import build_mask
        import cv2
        face = vision.decode(vision.example_path("face").read_bytes())
        code = vision.decode(vision.example_path("qr").read_bytes())[170:470, 170:470]
        for h, w in [(480, 720), (720, 480)]:
            for side in (64, 128, 192):
                for x, y in ((0, 0), (w-side, 0), (0, h-side), (w-side, h-side)):
                    src = np.full((h, w, 3), 230, np.uint8)
                    qx, qy = w-side-x, h-side-y
                    src[y:y+side, x:x+side] = cv2.resize(face, (side, side))
                    src[qy:qy+side, qx:qx+side] = cv2.resize(code, (side, side))
                    regions = [dict(category="face", id="F001", bbox=[x,y,x+side,y+side]),
                               dict(category="qr", id="Q001", bbox=[qx,qy,qx+side,qy+side], corners=[])]
                    mask = build_mask(src.shape, regions, ["Q001"])
                    data = cv2.imencode(".png", src)[1].tobytes()
                    with patch.object(vision, "infer", return_value=regions):
                        token, image, _ = vision.detect(data)
                    self.assertEqual(image, {"width": w, "height": h})
                    result = vision.decode(vision.render(data, token, ["Q001"], "solid", 60))
                    self.assertFalse(result[qy:qy+side, qx:qx+side].any())
                    np.testing.assert_array_equal(result[mask == 0], src[mask == 0])
                    self.assertFalse(mask[y:y+side, x:x+side].any())
