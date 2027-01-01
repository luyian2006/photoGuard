import unittest
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[3] / "PhotoGuard" / "B"))
from photoguard_b.inline import refine_inline,sentence_box


class InlineTests(unittest.TestCase):
    def test_address(self):
        for prefix in ("给你","寄至","称在"):
            line=prefix+"示例市中心区示例路3号"
            row=dict(text=line,hits=[dict(category="address",span=[0,len(line)])])
            self.assertEqual(refine_inline([row])[0]["hits"][0]["span"],[2,len(line)])

    def test_title_and_negative(self):
        for text,expected in [("被告为叶林先。",1),("我是李欣，您好",1),("我叫苏星，您好",1),
                              ("马路先行",0),("会员先生",0),("原告王强先生及代理人",1)]:
            row=dict(text=text,hits=[])
            refine_inline([row])
            self.assertEqual(len(refine_inline([row])[0]["hits"]),expected)

    def test_middle(self):
        img=np.full((36,180,3),245,np.uint8)
        for x in range(0,180,30):
            img[6:30,x+7:x+23]=10
        r=dict(text="我是李欣先生",confidence=.99,bbox=[0,0,180,36],corners=[[0,0],[180,0],[180,36],[0,36]],
               hits=[dict(category="person_name",span=[2,4])])
        box=sentence_box(img,r,lambda c:("李欣",.99))
        self.assertTrue(0<box[0]<60 and 120<box[2]<180)
        self.assertIsNone(sentence_box(img,r,lambda c:("李",.99)))
        self.assertIsNone(sentence_box(img,r,lambda c:("李欣",.6)))
        self.assertIsNone(sentence_box(img,r,lambda c:1/0))
        self.assertIsNone(sentence_box(img,dict(r,hits=r["hits"]*2),None))
