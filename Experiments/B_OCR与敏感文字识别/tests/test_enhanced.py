"""Offline regression tests with toy coefficients. No training weights required."""
import json
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "PhotoGuard" / "B"))
from photoguard_b.enhanced import EnhancedClassifier
from photoguard_b.service import TextService


def region(text, x=0, y=0):
    return dict(id=f"T{x}_{y}", text=text, bbox=[x,y,x+40,y+20],
                corners=[[x,y],[x+40,y],[x+40,y+20],[x,y+20]],
                category="text", source="paddleocr", confidence=.94, hits=[],
                sensitive_type=None, rule_version="2.0.0")


class EnhancedTests(unittest.TestCase):
    def setUp(self):
        model = dict(version=1, name=dict(weights={"first=林": 4}, bias=-2),
                     address=dict(weights={"市": 4}, idf={"市": 1}, bias=-2))
        self.classifier = EnhancedClassifier("unused.json")
        with patch.object(Path, "read_text", return_value=json.dumps(model)):
            self.classifier([])

    def test_preserve_and_add(self):
        raw = [region("林晓禾"), region("云山市新街", 100)]
        raw[0].update(hits=[dict(category="other_sensitive", reason="existing", span=[0,3])],
                      sensitive_type="other_sensitive")
        before = deepcopy(raw)
        results = self.classifier(raw)
        self.assertEqual(raw, before)
        for row, original in zip(results, before):
            self.assertEqual(row.keys(), original.keys())
            for key in row.keys()-{"hits","sensitive_type","rule_version"}:
                self.assertEqual(row[key], original[key])
        self.assertEqual(results[0]["hits"][0], raw[0]["hits"][0])
        self.assertEqual(results[0]["sensitive_type"], "other_sensitive")
        self.assertEqual(results[0]["hits"][1]["category"], "person_name")
        self.assertEqual(results[1]["sensitive_type"], "address")
        self.assertEqual(self.classifier(results), results)

    def test_column_and_empty_cell(self):
        rows = [region("姓名"), region("部门",100)]
        for y in [30,60,90,120]:
            rows.append(region("财务部",100,y))
            if y != 60:
                rows.append(region("赵一",0,y))
        rows += [region("合计",0,150),region("五人",0,180),region("其他",100,180)]
        self.assertEqual([r["text"] for r in self.classifier(rows) if r["hits"]], ["赵一"]*3)
        rows.append(region("普通词",50,0))
        self.assertFalse(any(r["hits"] for r in self.classifier(rows)))

    def test_address_continuation(self):
        rows = [region("住址"),region("东城区",80),region("安平路五号",80,30)]
        self.assertEqual([r["sensitive_type"] for r in self.classifier(rows)],
                         [None,"address","address"])
        rows.append(region("备注",0,30))
        self.assertFalse(any(r["hits"] for r in self.classifier(rows)))

    def test_service_boundary(self):
        class Engine:
            def detect(self, _):
                return [region("林晓禾"),region("备注",100)]
        frame = np.zeros((50,150,3),np.uint8)
        self.assertEqual(TextService(Engine).detect_bgr(frame)["display"]["detections"], [])
        service = TextService(Engine, self.classifier)
        out = service.detect_bgr(frame)
        self.assertEqual(set(out), {"regions","display"})
        self.assertEqual(len(out["regions"]),2)
        self.assertEqual(len(out["display"]["detections"]),1)
        self.assertEqual(set(out["display"]["detections"][0]),
                         {"category","id","bbox","text","matchReason","detectionType"})
        self.assertEqual(len(service.detect_bgr(frame,sensitive_only=False)["display"]["detections"]),2)

    def test_invalid_weights(self):
        with patch.object(Path, "read_text", return_value='{"version":42}'):
            with self.assertRaises(FileNotFoundError):
                EnhancedClassifier("bad.json")([])
