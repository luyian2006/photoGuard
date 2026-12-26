import unittest
from unittest.mock import patch
import numpy as np
from C import main, vision


@unittest.skipUnless(vision._b_to_c_display, "B handoff missing")
class TextBridge(unittest.TestCase):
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
