import unittest
import numpy as np
from algorithms.masks import build_mask, region_mask
from algorithms.redaction import redact


class TextMaskTest(unittest.TestCase):
    def test_text_and_mixed_mask(self):
        image = np.full((40, 60, 3), 255, np.uint8)
        text = dict(category="text", id="T0001", bbox=[12, 12, 28, 19],
                    corners=[[12, 14], [25, 12], [27, 16], [14, 18]])
        face = dict(category="face", id="F001", bbox=[0, 0, 10, 10])
        qr = dict(category="qr", id="Q001", bbox=[30, 20, 60, 40])
        mask = build_mask(image.shape, [face, qr, text], ["T0001", "F001"], 0)
        self.assertEqual(mask[15, 20], 255)
        self.assertEqual(mask[12, 12], 0)
        self.assertEqual(mask[1, 1], 255)
        self.assertFalse(mask[20:, 30:].any())
        self.assertEqual(np.count_nonzero(region_mask(image.shape, dict(text, corners=[]))), 112)
        self.assertTrue(np.array_equal(redact(image, mask)[mask == 0], image[mask == 0]))
