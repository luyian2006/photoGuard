import sys
import unittest
from copy import deepcopy
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[3] / "PhotoGuard" / "B"))
from photoguard_b.local_mask import local_mask, inline_fields, LocalDisplayService
from photoguard_b.service import TextService
from unittest.mock import patch
from photoguard_b.rules import apply_region_rules


class LocalMaskTests(unittest.TestCase):
    def setUp(self):
        self.img = np.full((40,120,3),250,np.uint8)
        for x in (6,28,50,72,94):
            self.img[9:31,x:x+16] = 15
        self.rows = apply_region_rules([dict(id="T1",category="text",text="姓名：秦双",bbox=[2,4,114,36],
            confidence=.99,corners=[[2,4],[114,4],[114,36],[2,36]])])

    def display_result(self, recognize):
        rows = self.rows + [dict(self.rows[0], id="T2", text="备注", hits=[], sensitive_type=None)]
        class Detector:
            def detect(self, image):
                return deepcopy(rows)
        with patch.object(LocalDisplayService, "classifier_type", return_value=lambda rs: rs):
            service = LocalDisplayService("unused", factory=Detector, recognize=recognize)
        return service.detect_bgr(self.img, sensitive_only=False)

    def test_display_only(self):
        result = self.display_result(lambda c: ("秦双", .99))
        first, second = result["display"]["detections"]
        self.assertEqual(result["regions"][0], self.rows[0])
        self.assertGreater(first["bbox"][0], self.rows[0]["bbox"][0])
        self.assertIn("局部复识通过", first["matchReason"])
        self.assertEqual(second["bbox"], self.rows[0]["bbox"])
        self.assertIsNone(second["matchReason"])

    def test_display_fallback(self):
        result = self.display_result(lambda c: ("不同", .99))
        self.assertEqual(result["display"]["detections"][0]["bbox"], self.rows[0]["bbox"])

    def test_original_service_retains_box(self):
        with patch("photoguard_b.service.TextDetector") as detector:
            detector.return_value.detect.return_value = self.rows
            result = TextService(factory=detector).detect_bgr(self.img)
        self.assertEqual(result["display"]["detections"][0]["bbox"],self.rows[0]["bbox"])

    def test_verified_keeps_original_regions(self):
        old = deepcopy(self.rows)
        m,d = local_mask(self.img,self.rows,["T1"],lambda crop:("秦双",.99))
        self.assertEqual(d["T1"]["reason"],"verified")
        self.assertTrue(m[9:31,72:110].all())
        self.assertFalse(m[:,:40].any())
        self.assertEqual(old,self.rows)

    def test_verification_failure(self):
        def broken(crop):
            raise RuntimeError()
        for fn in (broken,lambda c:("秦",1),lambda c:("秦双",.6)):
            m,d = local_mask(self.img,self.rows,["T1"],fn)
            self.assertTrue(m[4:36,2:114].all())
            self.assertFalse(m[:4].any())

    def test_skip_ambiguous_or_low_confidence(self):
        for changes in (dict(confidence=.5),dict(hits=self.rows[0]["hits"]*2),
                        dict(text="备注：秦双"),dict(corners=[[2,4],[114,19],[114,36],[2,36]])):
            _,d = local_mask(self.img,[dict(self.rows[0],**changes)],["T1"],None)
            self.assertEqual(d["T1"]["reason"],"full")

    def test_selection(self):
        self.assertFalse(local_mask(self.img,self.rows,[],None)[0].any())
        with self.assertRaises(ValueError):
            local_mask(self.img,self.rows,["missing"],None)

    def test_abbreviations(self):
        for text,want in [("收件：李明",True),("收货：秦双",True),("收货：已完成",False),
                          ("收件：未签收",False),("收件：地址",False)]:
            rows = inline_fields(apply_region_rules([dict(self.rows[0],text=text)]))
            self.assertEqual(bool(rows[0]["hits"]),want)
