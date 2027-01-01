import copy
import unittest

from photoguard_b.c_adapter import to_c_display
from photoguard_b.rules import suggest


class CAdapterTest(unittest.TestCase):
    def region(self, text="邮箱：demo@example.com"):
        return {"id": "T0001", "category": "text", "bbox": [1, 2, 99, 20],
                "text": text, "hits": suggest(text)}

    def test_filter_mapping_and_no_mutation(self):
        regions = [self.region(), dict(self.region("普通文字"), id="T0002")]
        saved = copy.deepcopy(regions)
        result = to_c_display(regions, 100, 30)
        self.assertEqual(len(result["detections"]), 1)
        self.assertEqual(result["detections"][0]["detectionType"], "电子邮箱")
        result["detections"][0]["bbox"][0] = 7
        self.assertEqual(regions, saved)
        all_items = to_c_display(regions, 100, 30, sensitive_only=False)["detections"]
        self.assertIsNone(all_items[1]["detectionType"])

    def test_multiple_hits_empty_and_invalid_geometry(self):
        r = self.region("邮箱：demo@example.com 手机：13800138000")
        self.assertEqual(to_c_display([r],100,30)["detections"][0]["detectionType"], "手机号、电子邮箱")
        self.assertEqual(to_c_display([],100,30)["detections"], [])
        with self.assertRaises(ValueError):
            to_c_display([r,r],100,30)
        with self.assertRaises(ValueError):
            to_c_display([dict(r,bbox=[1,2,101,20])],100,30)


if __name__ == "__main__":
    unittest.main()
