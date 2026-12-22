import copy
import unittest
from photoguard_b import rules, experimental_rules as candidate


def region(text, box, identifier='t'):
    return {'id': identifier, 'text': text, 'bbox': box}


class CandidateTests(unittest.TestCase):
    def test_order_positive_and_hard_negatives(self):
        positives = ['订单号：202612070001', '交易流水号:AB12345678', '运单号 SF1234567890']
        negatives = ['订单号：', '订单号：______', '商品型号：AB12345678', '批次号：202612070001',
                     '订单号：ABCDEF', '订单号：123', '订单号：123456商品', '订单号：202612070001XYZ中文']
        for text in positives + negatives:
            item = candidate.apply_region_rules([region(text, [0,0,400,20])])[0]
            self.assertEqual(any(h['category']=='other_sensitive' for h in item['hits']), text in positives, text)

    def test_unique_geometry_and_intervening_field(self):
        label = region('姓名：', [0,0,40,20], 'label')
        value = region('张三', [180,0,220,20], 'value')
        self.assertTrue(candidate.apply_region_rules([label,value])[1]['hits'])
        self.assertFalse(candidate.apply_region_rules([label,value,region('性别：',[80,0,120,20])])[1]['hits'])
        below = region('张三',[0,35,40,55], 'below')
        self.assertTrue(candidate.apply_region_rules([label,below])[1]['hits'])
        self.assertFalse(candidate.apply_region_rules([label,below,region('李四',[45,35,85,55])])[2]['hits'])
        self.assertFalse(candidate.apply_region_rules([label,region('年龄',[180,0,220,20])])[1]['hits'])

    def test_no_mutation_default_rules_and_student_policy(self):
        regions = [region('订单号：202612070001',[0,0,400,20])]
        before = copy.deepcopy(regions)
        self.assertFalse(rules.apply_region_rules(regions)[0]['hits'])
        self.assertTrue(candidate.apply_region_rules(regions)[0]['hits'])
        self.assertEqual(before, regions)
        self.assertFalse(rules.apply_region_rules([region('学号：2026001234',[0,0,400,20])])[0]['hits'])
        self.assertTrue(candidate.apply_region_rules([region('学号：2026001234',[0,0,400,20])])[0]['hits'])

    def test_field_headers_are_not_people_but_names_remain(self):
        for header in ('性别','关系','Name of contract','Name of','Name of registration authorities'):
            rows=[region('姓名',[0,0,40,20],'label'),region(header,[45,0,200,20],'value')]
            self.assertFalse(any(h['category']=='person_name' for h in candidate.apply_region_rules(rows)[1]['hits']),header)
        for text in ('姓名：张三','Name: Alice Smith'):
            self.assertTrue(any(h['category']=='person_name' for h in candidate.apply_region_rules([region(text,[0,0,300,20])])[0]['hits']))


if __name__ == '__main__':
    unittest.main()
