import sys
import unittest

from photoguard_b.c_adapter import to_c_display
from photoguard_b.mock import load_case, MockDetectionError


class MockContractTest(unittest.TestCase):
    def test_success_fixtures_match_adapter_and_geometry(self):
        for name in ('candidate','mixed','separate_name','ordinary','no_text'):
            case=load_case(name)
            self.assertEqual(case['display'],to_c_display(case['regions'],960,400))
            for r in case['regions']:
                self.assertTrue(all(0<=x<=960 and 0<=y<=400 for x,y in r['corners']))
        self.assertEqual(len(load_case('mixed')['display']['detections']),2)
        self.assertEqual(load_case('separate_name')['display']['detections'][0]['id'],'T0002')
        self.assertEqual(load_case('ordinary')['display']['detections'],[])
        self.assertNotEqual(load_case('ordinary')['regions'],[])
        self.assertEqual(load_case('no_text')['regions'],[])

    def test_errors_and_unknown_names(self):
        for name,code in [('invalid_image','INVALID_IMAGE'),('model_unavailable','MODEL_UNAVAILABLE'),('ocr_failed','OCR_FAILED')]:
            with self.assertRaises(MockDetectionError) as caught:load_case(name)
            self.assertEqual(caught.exception.code,code)
        with self.assertRaises(ValueError):load_case('../mock')


if __name__=='__main__':unittest.main()
