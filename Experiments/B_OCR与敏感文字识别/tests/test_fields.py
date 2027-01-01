import sys
import unittest
from pathlib import Path
from copy import deepcopy

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "PhotoGuard" / "B"))
from photoguard_b.fields import refine_fields
from photoguard_b.rules import apply_region_rules, valid_identity


def row(y, *values):
    result = []
    for i, value in enumerate(values):
        x = 110*i
        result.append(dict(id=f"T{y}_{i}", text=value, category="text", confidence=.9,
                           bbox=[x,y,x+90,y+25],
                           corners=[[x,y],[x+90,y],[x+90,y+25],[x,y+25]]))
    return result


class FieldTests(unittest.TestCase):
    def test_document_cue_not_validation(self):
        value = "110105194912310021"
        self.assertFalse(valid_identity(value))
        for key, want in [("身份证号",True),("证件号码",True),("订单编号",False),
                          ("身份证明名称",False),("付款编号",False)]:
            rows = refine_fields(apply_region_rules(row(0,key,value)))
            self.assertEqual(bool(rows[1]["hits"]),want)
            if want:
                self.assertIn("未确认",rows[1]["hits"][0]["reason"])
        rows = refine_fields(apply_region_rules(row(0,"身份证号","订单编号",value)))
        self.assertFalse(rows[2]["hits"])

    def test_split_email(self):
        for suffix,expected in [("om",True),("备注",False),("xy",False)]:
            rows = refine_fields(apply_region_rules(row(0,"demo@example.c")+row(30,suffix)))
            self.assertEqual(bool(rows[1]["hits"]),expected)

    def test_address_span_preserves_box(self):
        rows = apply_region_rules(row(0,"省（自治区）测试市新街道"))
        rows[0]["hits"] = [dict(category="address",span=[0,len(rows[0]["text"])],reason="test")]
        old = deepcopy(rows)
        after = refine_fields(rows)
        self.assertEqual(after[0]["hits"][0]["span"],[6,len(rows[0]["text"])])
        self.assertEqual(old[0]["bbox"],after[0]["bbox"])
        self.assertEqual(refine_fields(deepcopy(after)),after)

    def test_person_label_and_placeholder(self):
        for value,want in [("秦晴",True),("未提供",False),("工作单位",False),("部门",False)]:
            rs = refine_fields(apply_region_rules(row(0,"报销人姓名",value)))
            self.assertEqual(bool(rs[1]["hits"]),want)

    def test_only_suppress_header(self):
        for status in ["未提供", "无需填写", "不适用", "待确认"]:
            rows = refine_fields(apply_region_rules(row(0,"申请人姓名",status)))
            self.assertFalse(rows[1]["hits"])
        rs = refine_fields(apply_region_rules(row(0,"姓名","与本人关系")))
        self.assertFalse(rs[1]["hits"])
        rs = refine_fields(apply_region_rules(row(0,"姓名：秦晴")))
        self.assertTrue(rs[0]["hits"])
