import copy
import unittest
from photoguard_b import experimental_rules as candidate, rules, student_context as student


def region(text, box=None, identifier='t'):
    return {'id':identifier,'text':text,'bbox':box or [0,0,300,20]}


def student_hits(rows,pattern=None):
    return [[h for h in r['hits'] if h['category']=='student_id']
            for r in candidate.apply_region_rules(rows,pattern)]


class StudentTests(unittest.TestCase):
    def test_multischool_explicit_fields_and_nfkc_spans(self):
        for text,value in [('学号：42','42'),('学号：2026001234','2026001234'),
                           ('Student ID: AB-2025-019','AB-2025-019'),
                           ('student number S0098','S0098'),('Student No.: X_7','X_7'),
                           ('学号：ＡＢ２０２６００１','AB2026001'),
                           ('学号：A123 姓名：张三','A123')]:
            with self.subTest(text=text):
                hit=student_hits([region(text)])[0]
                self.assertEqual(len(hit),1)
                a,b=hit[0]['span']
                self.assertEqual(student.norm(text)[a:b],value)

    def test_hard_negatives_no_page_context(self):
        for text in ('2026001234','订单号：2026001234','电话：13800138000','年份：2026',
                     '学号：2026','学号：13800138000','学号：','学号：____','学号：未知',
                     'Student ID: unknown','Student ID: ABCDEF','学号：A123 B456',
                     '学号：12345678901234567890123456789012345678901234567890123456789012345',
                     '请提供学号：2026001234','学号规则：2026001234','订单学号：A123'):
            with self.subTest(text=text):self.assertFalse(student_hits([region(text)])[0])
        self.assertFalse(student_hits([region('学号',[0,0,40,20],'l'),region('A123',[800,800,900,820],'v')])[1])

    def test_unique_row_column_blockers_and_competition(self):
        label=region('Student ID:',[0,0,90,20],'l')
        right=region('AB123',[100,0,170,20],'v')
        below=region('XY123',[0,30,80,50],'b')
        self.assertEqual(student_hits([label,right])[1][0]['context_region_id'],'l')
        self.assertTrue(student_hits([label,below])[1])
        self.assertFalse(any(student_hits([label,right,below])))
        blocker=region('Phone:',[92,0,99,20],'p')
        self.assertFalse(student_hits([label,right,blocker])[1])
        # Two labels that both uniquely point at a value are not sufficient.
        second=region('学号',[0,-1,90,19],'l2')
        self.assertFalse(student_hits([label,second,right])[2])
        self.assertFalse(student_hits([label,region('订单号',[0,25,90,45],'o'),region('A123',[0,50,90,70],'v')])[2])

    def test_optional_profile_no_mutation_default_unchanged(self):
        rows=[region('学号：AB123')];before=copy.deepcopy(rows)
        self.assertTrue(student_hits(rows)[0])
        self.assertTrue(student_hits(rows,r'AB\d+')[0])
        self.assertFalse(student_hits(rows,r'\d+')[0])
        self.assertEqual(rows,before)
        self.assertFalse(rules.apply_region_rules(rows)[0]['hits'])


if __name__=='__main__':unittest.main()
