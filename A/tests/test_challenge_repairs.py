import unittest
from unittest.mock import patch

import cv2
import numpy as np
import qrcode

from algorithms import frozen_face as frozen
from algorithms.face_detector import reliable_face, _scale_proposals, _tighten_small_faces
from algorithms.qr_geometry import finder_anchors
from algorithms.deduplication import merge_duplicate_regions
from algorithms.qr_evidence import candidate_evidence


def qr_image(version=2, module=5):
    code=qrcode.QRCode(version=version,box_size=module,border=4)
    code.add_data('PhotoGuard regression')
    code.make(fit=False)
    return np.array(code.make_image().convert('RGB'))[:,:,::-1].copy()


def overlap(a,b):
    inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)


class ChallengeRepairs(unittest.TestCase):
    def test_small_upright_face_can_use_scale_support(self):
        r=dict(bbox=[20,30,30,44],detector_sources=[dict(source='A',score=.7),dict(source='B',score=.6)])
        self.assertFalse(reliable_face(r))
        r['detector_sources'] += [dict(source='A',score=.72,scale=s) for s in (2,3)]
        self.assertTrue(reliable_face(r))
        r['detector_sources'][-1]['scale']=2
        self.assertFalse(reliable_face(r))

    def test_scale_views_map_back_to_original_nonsquare_coordinates(self):
        sizes=[]
        def raw(net,current):
            h,w=current.shape[:2]
            sizes.append((h,w))
            return np.array([[w*.2,h*.3,w*.3,h*.4,.8]],np.float32)
        with patch('algorithms.face_detector._load',return_value=(object(),object())), \
             patch('algorithms.face_detector.resolve_model_path',return_value='unused'), \
             patch('algorithms.face_detector.f.raw_a',side_effect=raw):
            rows=_scale_proposals(np.zeros((200,300,3),np.uint8),None,(0,))
        self.assertEqual(sizes,[(400,600),(600,900)])
        self.assertTrue(all(r['bbox']==[60,60,90,80] for r in rows))
        self.assertEqual({r['detector_sources'][0]['scale'] for r in rows},{2,3})

    def test_scale_budget_and_allocation_error_handling(self):
        with patch('algorithms.face_detector._load') as load:
            self.assertEqual(_scale_proposals(np.zeros((900,1000,3),np.uint8),None,(0,)),[])
            load.assert_not_called()
        with patch('algorithms.face_detector._load',return_value=(object(),object())), \
             patch('algorithms.face_detector.resolve_model_path',return_value='unused'), \
             patch('algorithms.face_detector.f.raw_a',side_effect=MemoryError('allocation')):
            self.assertEqual(_scale_proposals(np.zeros((384,384,3),np.uint8),None,(0,)),[])

    def test_tight_box_survives_another_merge(self):
        region=dict(category='face',bbox=[10,10,40,40],confidence=.8,
                    detector_sources=[dict(source='A',score=.8,scale=2,bbox=[16,17,30,34])])
        _tighten_small_faces([region])
        self.assertEqual(region['bbox'],[16,17,30,34])

    def test_scrfd_early_score_floor_preserves_retained_proposals(self):
        rng=np.random.default_rng(271228)
        xy=rng.uniform(0,400,(200,2))
        rows=np.c_[xy,xy+rng.uniform(10,60,(200,2)),rng.uniform(.01,.95,200)].astype(np.float32)
        all_rows=frozen.near_duplicates(rows)
        early=frozen.near_duplicates(rows[rows[:,4]>=.3])
        np.testing.assert_array_equal(all_rows[all_rows[:,4]>=.3],early)

    def test_high_version_code_has_one_complete_anchor(self):
        image=qr_image(40,4)
        side=image.shape[0]
        boxes=finder_anchors(image)
        self.assertTrue(any(overlap(box,[16,16,side-16,side-16])>.85 for box in boxes))

    def test_projective_and_inverted_codes_generate_candidates(self):
        image=qr_image(2,8)
        side=image.shape[0]
        source=np.array([[32,32],[side-32,32],[side-32,side-32],[32,side-32]],np.float32)
        target=np.array([[527,246],[495,323],[520,459],[560,406]],np.float32)
        matrix=cv2.getPerspectiveTransform(source,target)
        warped=cv2.warpPerspective(image,matrix,(640,640),borderValue=(255,255,255))
        self.assertTrue(any(overlap(b,[495,246,560,459])>.7 for b in finder_anchors(warped)))
        self.assertTrue(finder_anchors(255-image))

    def test_multiple_codes_stay_separate(self):
        code=qr_image(2,5)
        h,w=code.shape[:2]
        image=np.full((h+40,2*w+100,3),255,np.uint8)
        image[20:20+h,20:20+w]=code
        image[20:20+h,w+80:2*w+80]=255-code
        boxes=finder_anchors(image)
        regions=[dict(category='qr',bbox=b,confidence=None) for b in boxes]
        self.assertEqual(len(merge_duplicate_regions(regions,qr_structural_anchors=boxes)),2)

    def test_nested_squares_without_timing_lines_do_not_create_an_anchor(self):
        image=qr_image(2,8)
        image[(4+6)*8:(4+7)*8,(4+8)*8:(4+17)*8]=255
        image[(4+8)*8:(4+17)*8,(4+6)*8:(4+7)*8]=255
        self.assertFalse(finder_anchors(image))

    def test_report_polygon_layout_and_duplicate_accounting(self):
        from tools.summarize_challenge import measure
        case=dict(n='Qtest',gt=[[10,10,20,20]],poly=[[10,10,20,10,20,20,10,20]],shape=[32,32])
        region=dict(category='qr',bbox=[10,10,20,20],confidence=None)
        metrics=measure(case,[region,region])
        __import__('json').dumps(metrics)
        self.assertEqual((metrics['tp'],metrics['fp'],metrics['coverage100']),(1,1,1))

    def test_structural_parent_absorbs_tiny_fragments_but_not_neighbor(self):
        boxes=[[0,0,800,800],[20,20,100,100],[600,600,680,680],[850,20,950,120]]
        regions=[dict(category='qr',bbox=b,confidence=None) for b in boxes]
        merged=merge_duplicate_regions(regions,qr_structural_anchors=[boxes[0],boxes[-1]])
        self.assertEqual(len(merged),2)
        self.assertEqual(merged[0]['merged_candidates'],3)

    def test_opencv_structure_alone_does_not_validate_a_texture(self):
        region=dict(bbox=[10,10,150,150],sources=[dict(method='opencv_structure')])
        self.assertFalse(candidate_evidence(np.zeros((160,160,3),np.uint8),region)['accepted'])

    def test_small_model_proposal_keeps_matrix_evidence_without_visible_rings(self):
        image=qr_image(2,1)
        region=dict(bbox=[4,4,29,29],sources=[dict(score=.6,source='full_image')])
        result=candidate_evidence(image,region)
        self.assertTrue(result['accepted'])
        self.assertEqual(result['reason'],'strong_matrix')


if __name__=='__main__':
    unittest.main()
