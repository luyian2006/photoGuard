import unittest
from C.vision import separate_padding


class PaddingTest(unittest.TestCase):
    def test_projected_inline_span(self):
        text = dict(bbox=[15, 12, 94, 60], _ocr_box=[12, 9, 40, 25])
        separate_padding(
            [text],
            [dict(bbox=[0, 8, 20, 70]), dict(bbox=[35, 54, 60, 65])],
            (50, 50),
            100,
            100,
        )
        self.assertEqual(text["bbox"], [21, 12, 94, 54])

    def test_real_overlap_kept(self):
        row = dict(bbox=[10, 12, 60, 70], _ocr_box=[14, 15, 55, 65])
        separate_padding([row], [dict(bbox=[20, 25, 55, 70])], (80, 80), 80, 80)
        self.assertEqual(row["bbox"], [10, 12, 60, 70])
