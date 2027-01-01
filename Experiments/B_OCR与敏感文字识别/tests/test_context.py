import unittest
from pathlib import Path
import sys
from copy import deepcopy

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "PhotoGuard" / "B"))
from photoguard_b.context import refine
from photoguard_b.rules import apply_region_rules


def line(parts, y=0):
    rows = []
    for i, s in enumerate(parts):
        x = i*100
        rows.append(dict(id=f"T{y}_{i}", text=s, category="text", confidence=.96,
                         source="paddleocr", bbox=[x,y,x+70,y+22],
                         corners=[[x,y],[x+70,y],[x+70,y+22],[x,y+22]]))
    return rows


class ContextTests(unittest.TestCase):
    def test_split_types_and_contract(self):
        for parts, category in [
            (["手机号码","138","0000","0000"], "phone"),
            (["邮箱","u@","example.org"], "email"),
            (["邮箱","u@ example.org"], "email"),
            (["身份证号","1101051949","1231002X"], "id_number"),
        ]:
            source = line(parts)
            rows = refine(apply_region_rules(source))
            self.assertEqual([r['sensitive_type'] for r in rows], [None]+[category]*(len(parts)-1))
            for old,new in zip(source,rows):
                self.assertTrue(all(old[k]==new[k] for k in old))
            self.assertEqual(refine(deepcopy(rows)),rows)

    def test_negative_and_unrelated(self):
        for parts in [["订单号","138","00000000"],["联系电话","128","12345678"],
                      ["身份证号","1101051949","12310020"],["邮箱","a","example.org"]]:
            self.assertFalse(any(r["hits"] for r in refine(apply_region_rules(line(parts)))))
        rows = line(["电话","138"])+line(["部门","编号","00000000"],50)
        self.assertFalse(any(r['hits'] for r in refine(apply_region_rules(rows))))

    def test_empty_interruption_only_for_valid_id(self):
        for check,expected in [('X',2),('0',0)]:
            r=line(["身份证号","1101051949","","1231002"+check])
            r[2]['bbox']=[190,0,205,22]
            r[3]['bbox']=[212,0,350,22]
            self.assertEqual(sum(bool(z['hits']) for z in refine(apply_region_rules(r))),expected)

    def test_table_suppression_is_local(self):
        r=line(["姓名","部门","工位"])+line(["周晓琳","采购科","A-1"],40)+line(["赵明","工程部","B-2"],80)
        rows=apply_region_rules(r)
        self.assertEqual(rows[1]['sensitive_type'],'person_name')
        rows[1]['hits'].append(dict(category='other_sensitive',reason='manual',span=[0,2]))
        result=refine(rows)
        self.assertEqual(result[1]['sensitive_type'],'other_sensitive')
        self.assertEqual([result[i]['sensitive_type'] for i in (3,6)],['person_name']*2)
        single=refine(apply_region_rules(line(["姓名","周晓琳","性别","女"])))
        self.assertEqual(single[1]['sensitive_type'],'person_name')
