import os
import unittest
from unittest.mock import patch

from photoguard_b.review044 import filters
from photoguard_b.runtime import configured_service
from photoguard_b.inline import InlineService


class SurnameTests(unittest.TestCase):
    def ranked(self, text, neighbor="热卖", start=273, people=(), hits=(), extra=()):
        row = dict(id=1, text=text, bbox=[150, 10, 270, 40], hits=hits)
        rows = [row, dict(id=2, text=neighbor, bbox=[start, 10, start+60, 40])]
        box = [142, 2, 278, 48]
        picks = [dict(row, bbox=box, detectionType="疑似姓名", matchReason="短中文以姓氏开头")]
        self.assertTrue(filters.weak(picks[0]))
        before = filters.reduce_short(rows, picks, [box], extra, people)
        self.assertEqual(before, [box])
        return bool(filters.reduce_ranked(rows, picks, before, extra, people))

    def test_padding_only(self):
        for text in ("实物拍摄", "闪电发货", "库存充足"):
            self.assertFalse(self.ranked(text))

    def test_independent_evidence(self):
        self.assertTrue(self.ranked("实一帆", "姓名", 65))
        self.assertTrue(self.ranked("库晓宁", people={1}))
        self.assertTrue(self.ranked("闪明", hits=[{"category": "person_name"}]))
        self.assertTrue(self.ranked("实物拍摄", start=265))
        self.assertTrue(self.ranked("库存充足", extra=[("rule", "id", [142, 2, 278, 48])]))
        for text in ("王宁", "张晓明", "欧阳晴川", "闪明", "实一帆", "库晓宁"):
            self.assertTrue(self.ranked(text))

    @patch.dict(os.environ, {"PHOTOGUARD_B_CONTEXT": "7", "PHOTOGUARD_B_LINEAR_MODEL": "unused"})
    def test_profile_dispatch(self):
        os.environ.pop("PHOTOGUARD_B_PROFILE", None)
        with patch.object(InlineService, "detect_bgr", return_value={"regions": [], "display": {"detections": []}}), \
                patch("photoguard_b.review044.enhance", return_value={"detections": []}) as enhance:
            configured_service().detect_bgr(None)
            self.assertEqual(enhance.call_args.kwargs, {"scoped": True, "bounded": True})
            os.environ["PHOTOGUARD_B_PROFILE"] = "045D"
            configured_service().detect_bgr(None)
            self.assertTrue(enhance.call_args.kwargs["ranked"])
            os.environ["PHOTOGUARD_B_PROFILE"] = "044D"
            configured_service().detect_bgr(None)
            self.assertFalse(enhance.call_args.kwargs["ranked"])
            os.environ["PHOTOGUARD_B_PROFILE"] = "017"
            self.assertIs(type(configured_service()), InlineService)

