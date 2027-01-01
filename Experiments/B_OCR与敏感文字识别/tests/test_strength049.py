"""Test the four-level catalog with fabricated OCR evidence."""
import unittest

from photoguard_b.strength049 import catalog_for


class StrengthTest(unittest.TestCase):
    def test_independent_sources(self):
        rows = [dict(id=str(i), bbox=[0, 100*i, 120, 100*i+20],
                     category="text", text=text) for i, text in
                enumerate(["12345678901", "就诊日期", "周宁", "待复核"])]
        rows[0]["hits"] = [{"category": "phone"}]
        picks = [dict(id=r["id"], detectionType=t, matchReason="")
                 for r, t in zip(rows, ["电话", "个人关联日期", "姓名", "其他"])]
        page = dict(regions=rows, display=dict(detections=[picks[0]]))
        levels = catalog_for(page, picks, people={"2"}, structured=[])["levels"]
        self.assertEqual([x["addedIds"] for x in levels], [["0"], ["1"], ["2"], ["3"]])
        self.assertEqual([x["count"] for x in levels], [1, 2, 3, 4])

    def test_empty_image(self):
        page = dict(regions=[], display=dict(detections=[]))
        levels = catalog_for(page, [], people=set(), structured=[])["levels"]
        self.assertEqual([x["count"] for x in levels], [0]*4)
