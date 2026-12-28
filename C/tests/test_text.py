import hashlib
import os
import unittest
from unittest.mock import patch
import numpy as np
from C import main, vision


@unittest.skipUnless(vision._b_to_c_display, "B handoff missing")
class TextBridge(unittest.TestCase):
    @patch.dict(os.environ, {"PHOTOGUARD_B_PROFILE": "045D"})
    def test_oblique_text_export_leaves_bbox_corners_available(self):
        src = np.full((240, 360, 3), 224, np.uint8)
        body = vision.cv2.imencode(".png", src)[1].tobytes()
        points = vision.cv2.boxPoints(((170, 120), (220, 19), 29)).tolist()
        pick = dict(id="T0001", category="text", bbox=[54, 45, 286, 195], text="contact@example.test",
                    detectionType="电子邮箱", matchReason="邮箱")
        raw = dict(pick, bbox=[69, 58, 271, 182], corners=points)
        neighbor = dict(pick, id="T0002", bbox=[58, 160, 95, 185], text="其他")
        result = dict(regions=[raw], display=dict(image=dict(width=360, height=240),
                                                   detections=[pick, neighbor]))
        with patch.object(vision, "infer", return_value=[]), patch.object(vision, "_text_detector") as detector:
            detector.detect_bgr.return_value = result
            token, _, rows = vision.detect(body)
        self.addCleanup(vision.discard, token)
        self.assertIn("corners", main.display_regions(rows)[0])
        clean = vision.decode(vision.render(body, token, ["T0001"], "solid", 60))
        self.assertEqual(int(clean[120,170,0]), 0)
        self.assertEqual(int(clean[170,67,0]), 224)
        raw_mask = vision.region_mask(src.shape, dict(raw, category="qr"))
        self.assertTrue(np.all(clean[raw_mask != 0] == 0))
        self.assertLess(np.count_nonzero(clean[:,:,0] == 0), .65 * 232 * 150)
        raw["_core"] = [100, 80, 230, 150]
        self.assertNotIn("corners", vision._join_text([raw], [pick], (360, 240))[0])

    def test_home_references_current_app_script(self):
        from C import main
        revision = hashlib.sha256((main.web_dir / "app.js").read_bytes()).hexdigest()[:16]
        page = main.home()
        self.assertIn(f"/static/app.js?v={revision}".encode(), page.body)
        self.assertEqual(page.headers["Cache-Control"], "no-cache")

    def test_samples(self):
        from photoguard_b.mock import load_case
        for name in main.B_SAMPLES:
            result = main.text_example(name)
            self.assertEqual(result["detections"], load_case(name)["display"]["detections"])
        self.assertEqual(main.text_example("ordinary")["text_detection"], "ordinary")
        self.assertEqual(main.text_example("no_text")["text_detection"], "no_text")

    def test_combined(self):
        from photoguard_b.mock import load_case
        src = np.full((400, 960, 3), 224, np.uint8)
        body = vision.cv2.imencode(".png", src)[1].tobytes()
        face = dict(category="face", bbox=[10, 10, 40, 40], id="F001", confidence=.8)
        with patch.object(vision, "infer", return_value=[face]), patch.object(vision, "_text_detector") as detector:
            detector.detect_bgr.return_value = load_case("mixed")
            token, _, rows, status = vision.detect(body, with_status=True)
            self.addCleanup(vision.discard, token)
            self.assertEqual(status, "ready")
            self.assertEqual([r["id"] for r in rows], ["F001", "T0001", "T0002"])
            self.assertNotIn("hits", main.display_regions(rows)[1])
            for ids in (["T0001"], ["F001"], ["F001", "T0001"]):
                result = vision.decode(vision.render(body, token, ids, "solid", 60))
                self.assertEqual(int(result[20,20,0]), 0 if "F001" in ids else 224)
                self.assertEqual(int(result[80,40,0]), 0 if "T0001" in ids else 224)
                self.assertEqual(int(result[180,40,0]), 224)
            detector.detect_bgr.side_effect = RuntimeError()
            self.assertEqual(vision._detect_text(src), ([], "failed"))
            self.assertEqual(vision.detect(vision.example_path("blank").read_bytes(), "blank", with_status=True)[3], "skipped")

    def test_narrow_display_box_controls_export(self):
        from photoguard_b.mock import load_case
        result = load_case("mixed")
        row = result["display"]["detections"][0]
        orig = next(r for r in result["regions"] if r["id"] == row["id"])
        x, y, right, bottom = orig["bbox"]
        row["bbox"] = [x + 10, y, right - 10, bottom]
        src = np.full((400, 960, 3), 224, np.uint8)
        body = vision.cv2.imencode(".png", src)[1].tobytes()
        with patch.object(vision, "infer", return_value=[]), patch.object(vision, "_text_detector") as detector:
            detector.detect_bgr.return_value = result
            token, _, rows = vision.detect(body)
        self.addCleanup(vision.discard, token)
        self.assertEqual(main.display_regions(rows)[0]["bbox"], row["bbox"])
        self.assertEqual(orig["bbox"], [x, y, right, bottom])
        exported = vision.render(body, token, [row["id"]], "solid", 100)
        src[y:bottom, x+10:right-10] = 0
        np.testing.assert_array_equal(vision.decode(exported), src)
