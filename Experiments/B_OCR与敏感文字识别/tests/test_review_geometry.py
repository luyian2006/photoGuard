import unittest
from unittest.mock import patch

import numpy as np

from photoguard_b import review044
from photoguard_b.review044 import geometry


def candidate(key, text, bounds, kind, reason="基础检测"):
    return dict(id=key, text=text, category="text", bbox=bounds,
                detectionType=kind, matchReason=reason)


class GeometryTest(unittest.TestCase):
    def test_vertical_address_keeps_independent_candidate(self):
        rows = [
            dict(id="T0001", text="地址：星桥市晴川路28号", category="text",
                 bbox=[143, 58, 192, 742], hits=[{"category": "address", "span": [3, 14]}]),
            dict(id="T0002", text="周宁", category="text",
                 bbox=[271, 350, 455, 389], hits=[{"category": "person_name", "span": [0, 2]}]),
        ]
        image = np.full((1100, 560, 3), 255, np.uint8)
        direct = [candidate(row["id"], row["text"], row["bbox"], kind)
                  for row, kind in zip(rows, ("地址", "姓名"))]
        page = dict(regions=rows, display=dict(image=dict(width=560, height=1100), detections=direct))
        with patch.object(review044.ner, "infer", return_value=[False, True]):
            result = review044.enhance(page, image, scoped=True, bounded=True)
        boxes = {item["id"]: item["bbox"] for item in result["detections"]}
        self.assertEqual(boxes.keys(), {"T0001", "T0002"})
        self.assertEqual(boxes["T0001"], [114, 29, 221, 771])
        self.assertTrue(geometry.contains(boxes["T0002"], rows[1]["bbox"]))

    def test_whole_image_name_fallback_preserves_ocr_and_direct_hits(self):
        core = [23, 0, 214, 311]
        box = [0, 0, 247, 335]
        item = candidate("T0001", "周宁", box, "疑似姓名", "姓名补选，请复核")
        row = dict(item, bbox=core, hits=[])
        page = dict(regions=[row], display=dict(image=dict(width=247, height=335), detections=[]))
        self.assertEqual(geometry.before_dedup(page, [item])[0]["bbox"], core)
        page["display"]["detections"] = [item]
        self.assertEqual(geometry.before_dedup(page, [item])[0]["bbox"], box)

    def test_email_drops_verified_label_side_and_keeps_outer_vertical_margin(self):
        text = "邮箱：zhou@example.test"
        broad = candidate("T0001", text, [0, 8, 244, 74], "电子邮箱")
        row = dict(broad, bbox=[10,20,230,62], hits=[dict(category="email", span=[3,len(text)])])
        original = dict(broad, bbox=[58,20,230,62], matchReason="局部复识通过，仅遮挡字段值")
        page = dict(regions=[row], display=dict(detections=[original]))
        self.assertEqual(geometry.after_review(page, dict(detections=[broad]), margin=False)
                         ["detections"][0]["bbox"], [58, 8, 244, 74])
        row["hits"].append(dict(category="person_name", span=[0,2]))
        self.assertEqual(geometry.after_review(page, dict(detections=[broad]), margin=False)
                         ["detections"][0]["bbox"], broad["bbox"])
