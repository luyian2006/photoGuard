import unittest
from unittest.mock import patch

import numpy as np

from algorithms.rotation import rotate_image, inverse_bbox
from algorithms.face_detector import detect_faces
from algorithms.deduplication import merge_duplicate_regions


def qr(box):
    return dict(category='qr',bbox=box,confidence=None,corners=[])


class Rotation(unittest.TestCase):
    def setUp(self):
        rescue=patch('algorithms.face_detector._scale_proposals',return_value=[])
        rescue.start()
        self.addCleanup(rescue.stop)

    def test_half_open_mapping_matches_pixels_for_nonsquare_image(self):
        for box in ([1,2,6,5],[0,0,9,7],[0,1,1,7],[8,6,9,7]):
            mask=np.zeros((7,9),np.uint8)
            x1,y1,x2,y2=box; mask[y1:y2,x1:x2]=1
            for angle in (0,90,180,270):
                rotated=rotate_image(mask,angle)
                ys,xs=np.where(rotated)
                view=[int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)]
                self.assertEqual(inverse_bbox(view,angle,9,7),box)

    def test_mixed_orientation_faces_are_both_detected(self):
        image=np.zeros((100,200,3),np.uint8)
        outputs=[(np.array([[10,10,40,40,.95]]),[[{'source':'A','score':.95}]]),
                 (np.array([[20,120,60,160,.95]]),[[{'source':'B','score':.95}]]),
                 (np.empty((0,5)),[]),(np.empty((0,5)),[])]
        with patch('algorithms.face_detector.detect_rows',side_effect=outputs) as raw:
            result=detect_faces(image,'unused')
        self.assertEqual(raw.call_count,4)
        self.assertEqual([r['bbox'] for r in result],[[10,10,40,40],[120,40,160,80]])
        self.assertEqual(result[1]['detector_sources'][0]['rotation_degrees'],90)

    def test_multiview_same_face_is_merged(self):
        image=np.zeros((100,100,3),np.uint8)
        outputs=[(np.array([[20,20,80,80,.95]]),[[{'source':'A','score':.95}]])]*4
        with patch('algorithms.face_detector.detect_rows',side_effect=outputs):
            result=detect_faces(image,'unused')
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['merged_candidates'],4)

    def test_invalid_rotation_and_single_view(self):
        with self.assertRaises(ValueError):
            detect_faces(np.zeros((10,10,3),np.uint8),'unused',rotations=(45,))
        with patch('algorithms.face_detector.detect_rows',return_value=(np.empty((0,5)),[])) as raw:
            self.assertEqual(detect_faces(np.zeros((10,10,3),np.uint8),'unused',rotations=(0,)),[])
            self.assertEqual(raw.call_count,1)

    def test_rotated_qr_fragments_use_full_box_anchor(self):
        # Old policy rejected this offset fragment due to area and center gates.
        regions=[qr([155,631,408,830]),qr([118,442,571,840])]
        result=merge_duplicate_regions(regions)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['bbox'],[118,442,571,840])

    def test_broad_qr_box_does_not_swallow_two_separate_codes(self):
        regions=[qr([0,0,200,160]),qr([10,20,85,100]),qr([110,20,185,100])]
        self.assertEqual(len(merge_duplicate_regions(regions)),3)

    def test_structural_anchor_disambiguates_disjoint_fragments(self):
        regions=[qr([0,0,200,200]),qr([10,10,90,90]),qr([110,110,190,190])]
        result=merge_duplicate_regions(regions,qr_structural_anchors=[[5,5,195,195]])
        self.assertEqual(len(result),1)
        result=merge_duplicate_regions(regions,qr_structural_anchors=[[10,10,90,90],[110,110,190,190]])
        self.assertEqual(len(result),3)

    def test_real_rotated_qr_offset_fragments_share_structure(self):
        boxes=[[150,466,465,739],[143,521,454,840],[155,631,408,830],
               [118,442,571,779],[185,542,507,831]]
        result=merge_duplicate_regions([qr(b) for b in boxes],qr_structural_anchors=[[171,491,498,818]])
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['bbox'],[118,442,571,840])
        self.assertEqual(result[0]['merged_candidates'],5)

    def test_tiny_qr_inside_large_candidate_is_not_absorbed(self):
        self.assertEqual(len(merge_duplicate_regions([qr([0,0,200,200]),qr([10,10,30,30])])),2)


if __name__=='__main__':
    unittest.main()
