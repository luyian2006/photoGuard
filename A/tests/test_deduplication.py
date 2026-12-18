import copy
import unittest

import numpy as np

from algorithms.deduplication import merge_duplicate_regions
from algorithms.masks import build_mask
from algorithms.regions import assign_ids


def face(box, score=.8, source="A"):
    return dict(category="face", bbox=box, confidence=score,
                detector_sources=[dict(source=source, score=score)])


def qr(box):
    return dict(category="qr", bbox=box, confidence=None, corners=[], geometry="bbox_fallback")


class Deduplication(unittest.TestCase):
    def test_cross_model_faces_merge_without_comparing_scores(self):
        regions = [face([10, 10, 60, 70], .6), face([12, 8, 62, 72], .95, "B")]
        before = copy.deepcopy(regions)
        result = merge_duplicate_regions(regions)
        self.assertEqual(regions, before)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["bbox"], [10, 8, 62, 72])
        self.assertEqual(result[0]["confidence"], .6)
        self.assertEqual(len(result[0]["detector_sources"]), 2)

    def test_reported_mixed_qr_boxes_become_one(self):
        regions = [qr([480, 116, 843, 417]), qr([481, 123, 770, 360]), qr([472, 167, 779, 488])]
        result = merge_duplicate_regions(regions)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["bbox"], [472, 116, 843, 488])
        self.assertEqual(result[0]["merged_candidates"], 3)

    def test_overlapping_distinct_faces_survive(self):
        # IoU .54, but distinct centers: plain IoU NMS would remove a neighbor.
        regions = [face([0, 0, 100, 100]), face([30, 0, 130, 100])]
        self.assertEqual(len(merge_duplicate_regions(regions)), 2)

    def test_separate_codes_and_categories_survive(self):
        regions = [qr([0, 0, 60, 60]), qr([50, 0, 110, 60]), face([0, 0, 60, 60])]
        self.assertEqual(len(merge_duplicate_regions(regions)), 3)

    def test_small_face_inside_large_face_survives(self):
        self.assertEqual(len(merge_duplicate_regions([
            face([0, 0, 100, 100]), face([40, 40, 60, 60])])), 2)

    def test_fixed_anchor_prevents_chain_merge(self):
        result = merge_duplicate_regions([face([0, 0, 100, 100]),
                                           face([20, 0, 120, 100]),
                                           face([40, 0, 140, 100])])
        self.assertEqual(len(result), 2)

    def test_merged_mask_preserves_candidate_coverage(self):
        regions = [face([10, 10, 60, 70]), face([12, 8, 62, 72])]
        raw = assign_ids(regions, "F")
        merged = assign_ids(merge_duplicate_regions(regions), "F")
        original_mask = build_mask((100, 100, 3), raw, [r["id"] for r in raw])
        merged_mask = build_mask((100, 100, 3), merged, [r["id"] for r in merged])
        self.assertTrue(np.all(merged_mask[original_mask != 0] != 0))
        self.assertEqual(merged[0]["id"], "F001")

    def test_empty_and_singleton(self):
        self.assertEqual(merge_duplicate_regions([]), [])
        regions = [face([10, 10, 60, 70])]
        self.assertEqual(merge_duplicate_regions(regions), regions)


if __name__ == "__main__":
    unittest.main()
