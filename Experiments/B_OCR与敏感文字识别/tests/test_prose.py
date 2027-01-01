import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3] / "PhotoGuard" / "B"))
from photoguard_b.prose import refine_prose
import unicodedata


def extract(s):
    rows=refine_prose([dict(text=s,hits=[])])
    return [(h["category"],unicodedata.normalize("NFKC",s)[slice(*h["span"])]) for h in rows[0]["hits"]]


class ProseTests(unittest.TestCase):
    def test_name(self):
        self.assertEqual(extract("尊敬的陈霞女士，您好"),[("person_name","陈霞")])
        self.assertEqual(extract("欧阳小明先生"),[("person_name","欧阳小明")])

    def test_address(self):
        address="杭州市西湖区示例路15号3栋106室"
        self.assertEqual(extract("住在"+address+"。"),[("address",address)])

    def test_context(self):
        self.assertEqual(extract("请致电010-88887777"),[("phone","010-88887777")])
        self.assertEqual(extract("身份证号：970001234567890123"),[("id_number","970001234567890123")])

    def test_negatives(self):
        for s in ("各位先生女士","顾客先生","订单编号970001234567890123","货号010-88887777","城市区域道路交通"):
            self.assertEqual(extract(s),[])

    def test_multiple_and_stable(self):
        rows=[dict(text="李明先生，张军先生",hits=[])]
        refine_prose(rows)
        refine_prose(rows)
        self.assertEqual(len(rows[0]["hits"]),2)
