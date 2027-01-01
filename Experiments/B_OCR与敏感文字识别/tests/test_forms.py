import sys
import unittest
from pathlib import Path
from copy import deepcopy

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "PhotoGuard" / "B"))
from photoguard_b.forms import refine_forms
from photoguard_b.rules import apply_region_rules


def line(y, *parts):
    rows = []
    for i, s in enumerate(parts):
        x = 100*i
        rows.append(dict(id=f"T{y}_{i}", text=s, category="text", confidence=.96,
                         source="paddleocr", bbox=[x,y,x+78,y+22],
                         corners=[[x,y],[x+78,y],[x+78,y+22],[x,y+22]]))
    return rows


class FormTests(unittest.TestCase):
    def test_role_column_requires_anchor_and_stops_at_footer(self):
        rows = apply_region_rules(line(0,"负责人","计划") + line(36,"李安","1") +
                                  line(72,"秦晴","2") + line(108,"备注","3") + line(144,"张三","4"))
        self.assertFalse(any(r["hits"] for r in refine_forms(deepcopy(rows))))
        rows[4]["hits"] = [dict(category="person_name", reason="test", span=[0,2])]
        before = deepcopy(rows)
        after = refine_forms(rows)
        self.assertEqual(after[2]["hits"][0]["context_region_id"], "T0_0")
        self.assertFalse(after[8]["hits"])
        for p,q in zip(before, after):
            for key in ("id", "bbox", "corners", "text", "confidence"):
                self.assertEqual(p[key], q[key])

    def test_no_extension_past_last_anchor(self):
        rows = apply_region_rules(line(0,"负责人","计划") + line(36,"李安","1") +
                                  line(72,"王主管","2"))
        rows[2]["hits"] = [dict(category="person_name", reason="test", span=[0,2])]
        self.assertFalse(refine_forms(rows)[4]["hits"])

    def test_family_relation_and_nearby_non_name(self):
        for role, value, wanted in [("父女","陆晓",True),("父女","办公室部",False),
                                    ("父亲","未填写",False),("员工","行政",False)]:
            rows = line(0,"关系","姓名","电话")+line(50,role,value,"1")
            self.assertEqual(bool(refine_forms(apply_region_rules(rows))[4]["hits"]),wanted)

    def test_address_and_stop(self):
        rows = line(0,"户籍地址","杭州市西湖区","文三路28号","联系电话","上海市徐汇区")
        output = refine_forms(apply_region_rules(rows))
        self.assertEqual([r["sensitive_type"] for r in output],[None,"address","address",None,None])
        self.assertEqual(refine_forms(deepcopy(output)),output)

    def test_no_match_for_placeholder(self):
        for value in ["请填写","详细地址","省（区、市）","同上","市场营销"]:
            self.assertFalse(refine_forms(apply_region_rules(line(0,"户籍地址",value)))[1]["hits"])
