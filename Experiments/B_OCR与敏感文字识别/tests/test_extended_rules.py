import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3] / "PhotoGuard" / "B"))
from photoguard_b.rules import suggest, apply_region_rules, valid_identity, valid_luhn


class ExtendedRulesTest(unittest.TestCase):
    def categories(self,text):return {h['category'] for h in suggest(text)}

    def test_context_values(self):
        for text,expected in [('姓名：张三','person_name'),('联系人: Alice Smith','person_name'),
                              ('地址：北京市海淀区测试路1号','address'),('验证码：123456','other_sensitive'),
                              ('出生日期：2001-01-02','other_sensitive'),('护照号：E12345678','id_number'),
                              ('银行卡号：4111 1111 1111 1111','bank_account')]:
            self.assertIn(expected,self.categories(text),text)

    def test_negatives(self):
        for text in ['姓名：','地址：','张三','海淀区','订单号：1234567890','姓名：未知','账号：0000000000000000']:
            self.assertEqual(self.categories(text),set(),text)
        self.assertFalse(valid_identity('110105194912310021'))
        self.assertTrue(valid_identity('11010519491231002X'))
        self.assertIn('id_number',self.categories('11010519491231002X'))
        self.assertFalse(valid_luhn('4111111111111112'))

    def test_separate_field_geometry(self):
        rows=[{'id':'label','text':'姓名：','bbox':[0,0,50,20]},
              {'id':'value','text':'张三','bbox':[60,0,120,20]},
              {'id':'far','text':'李四','bbox':[60,150,120,170]}]
        result=apply_region_rules(rows)
        self.assertEqual(result[1]['sensitive_type'],'person_name')
        self.assertIsNone(result[0]['sensitive_type'])
        self.assertIsNone(result[2]['sensitive_type'])
        self.assertNotIn('hits',rows[0])

    def test_no_cross_row_or_right_label_leak(self):
        rows=[{'id':'v','text':'张三','bbox':[0,0,50,20]},
              {'id':'l','text':'姓名：','bbox':[60,0,110,20]}]
        self.assertIsNone(apply_region_rules(rows)[0]['sensitive_type'])

    def test_context_student_remains_opt_in(self):
        rows=[{'id':'l','text':'学号：','bbox':[0,0,50,20]},
              {'id':'v','text':'2026123456','bbox':[60,0,200,20]}]
        self.assertIsNone(apply_region_rules(rows)[1]['sensitive_type'])
        self.assertEqual(apply_region_rules(rows,r'(?<!\d)\d{10}(?!\d)')[1]['sensitive_type'],'student_id')

if __name__=='__main__':unittest.main()
