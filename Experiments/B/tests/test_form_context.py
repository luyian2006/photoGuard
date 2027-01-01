import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3] / "PhotoGuard" / "B"))
from photoguard_b.form_context import refine_context
from photoguard_b.rules import apply_region_rules


def run_case(*entries):
    rows = [dict(id=str(i), text=s, category="text", bbox=[x,y,x+80,y+30],
                 corners=[[x,y],[x+80,y],[x+80,y+30],[x,y+30]])
            for i,(x,y,s) in enumerate(entries)]
    return [r["sensitive_type"] for r in refine_context(apply_region_rules(rows))]


class FormContextTests(unittest.TestCase):
    def test_embedded(self):
        for s in ("（监护人）姓名顾宁身份证号","*姓名：魏青松","经办人姓名：白虹"):
            self.assertEqual(run_case((0,0,s)),["person_name"])
        for s in ("申请人姓名及家庭地址","家长姓名：待填写","培训岗位"):
            self.assertEqual(run_case((0,0,s)),[None])

    def test_age_column(self):
        head = [(0,0,"姓名"),(140,0,"年龄"),(250,0,"政治面貌")]
        self.assertEqual(run_case(*head,(0,50,"苏平"),(140,50,"28")),
                         [None,None,None,"person_name",None])
        self.assertFalse(any(run_case(*head,(0,50,"苏平"),(140,50,"待定"))))

    def test_number_split(self):
        parts = [(130,0,"97000123456789"),(130,35,"0123")]
        self.assertEqual(run_case((0,10,"证件号码"),*parts),[None,"id_number","id_number"])
        self.assertFalse(any(run_case((0,10,"订单编号"),*parts)))

    def test_address_continuation(self):
        self.assertEqual(run_case((0,10,"原户籍地址"),(120,0,"测试省松江市"),(120,35,"海棠街5号")),
                         [None,"address","address"])
        self.assertIsNone(run_case((0,10,"原户籍地址"),(120,0,"测试省松江市"),(120,35,"备注"))[-1])
