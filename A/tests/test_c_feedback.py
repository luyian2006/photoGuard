import unittest
from unittest.mock import patch
from types import SimpleNamespace

import numpy as np

from algorithms.deduplication import merge_duplicate_regions
from algorithms.face_detector import detect_faces, reliable_face
from algorithms.inference_limits import local_windows, allocation_failure
from algorithms.qr_detector import _cover_fragment, _predict, detect_qr_codes
from algorithms.regions import assign_ids
from algorithms.masks import build_mask
from algorithms.redaction import redact


def face(box):
    return dict(category='face',bbox=box,confidence=.95,
                detector_sources=[dict(source='A',score=.95)])


class CFeedback(unittest.TestCase):
    def setUp(self):
        rescue=patch('algorithms.face_detector._scale_proposals',return_value=[])
        rescue.start()
        self.addCleanup(rescue.stop)

    def test_reported_occluded_faces_merge_in_either_priority_order(self):
        for a,b in [([181,62,306,205],[202,96,290,163]),
                    ([166,72,294,191],[167,78,293,246]),
                    ([153,103,350,331],[237,135,330,246]),
                    ([174,132,505,683],[222,414,417,639])]:
            for boxes in ((a,b),(b,a)):
                result=merge_duplicate_regions([face(box) for box in boxes])
                self.assertEqual(len(result),1)
                self.assertEqual(result[0]['bbox'],[min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3])])

    def test_partial_qr_coverage_and_actual_solid_redaction(self):
        for box,gt in [([881,213,1011,293],[875,211,1015,347]),
                       ([277,116,461,223],[279,120,463,297]),
                       ([157,117,470,311],[157,139,469,400]),
                       ([303,247,521,404],[293,240,527,467]),
                       ([301,244,522,432],[293,240,527,467])]:
            result=_cover_fragment(box,1200,800)
            self.assertTrue(result[0]<=gt[0] and result[1]<=gt[1] and result[2]>=gt[2] and result[3]>=gt[3])
            image=np.full((800,1200,3),255,np.uint8)
            regions=assign_ids([dict(category='qr',bbox=result,confidence=None,corners=[])],'Q')
            mask=build_mask(image.shape,regions,['Q001'],expand=0)
            output=redact(image,mask,'solid')
            x1,y1,x2,y2=gt
            self.assertFalse(output[y1:y2,x1:x2].any())
            np.testing.assert_array_equal(output[mask==0],image[mask==0])

    def test_thin_crop_fragment_merges_before_coverage_compensation(self):
        regions=[dict(category='qr',bbox=b,confidence=None,corners=[])
                 for b in ([181,88,304,145],[177,74,307,199])]
        result=merge_duplicate_regions(regions)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['bbox'],[177,74,307,199])

    def test_unconfirmed_rescue_gets_a_larger_privacy_margin(self):
        box=_cover_fragment([278,89,609,420],900,675,.12)
        self.assertLessEqual(box[0],240)
        self.assertGreaterEqual(box[2],625)

    def test_ambiguous_qr_parent_can_merge_a_near_identical_view(self):
        regions=[dict(category='qr',bbox=b,confidence=None,corners=[])
                 for b in ([0,0,200,200],[10,10,190,190],[10,10,90,90],[110,110,190,190])]
        result=merge_duplicate_regions(regions)
        self.assertEqual(len(result),3)
        self.assertEqual(result[0]['merged_candidates'],2)

    def test_qr_group_envelope_absorbs_remaining_occlusion_fragment(self):
        groups=[dict(category='qr',bbox=b,confidence=None,corners=[],merged_candidates=3)
                for b in ([158,115,470,313],[160,132,367,296])]
        result=merge_duplicate_regions(groups)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['merged_candidates'],6)
        broad=[dict(category='qr',bbox=b,confidence=None,corners=[])
               for b in ([0,0,200,160],[10,20,85,100],[110,20,185,100])]
        self.assertEqual(len(merge_duplicate_regions(merge_duplicate_regions(broad))),3)

    def test_full_resolution_coordinates_and_memory_retry(self):
        # A sparse 24MP input exercises bounded views without model allocations.
        image=np.zeros((4000,6000,3),np.uint8)
        shapes=[]
        def rows(view,path):
            shapes.append(view.shape)
            if len(shapes)==1:
                raise MemoryError('injected allocation failure')
            h,w=view.shape[:2]
            return np.array([[w*.25,h*.25,w*.5,h*.5,.95]]),[[dict(source='A',score=.95)]]
        with patch('algorithms.face_detector.detect_rows',side_effect=rows):
            result=detect_faces(image,'unused',rotations=(0,))
        self.assertEqual(max(shapes[0][:2]),1600)
        self.assertEqual(max(shapes[1][:2]),960)
        self.assertEqual(result[0]['bbox'],[1500,1000,3000,2000])

    def test_non_memory_errors_propagate(self):
        self.assertTrue(allocation_failure(RuntimeError('OpenCV: (-4:Insufficient memory) Failed to allocate 500000 bytes')))
        self.assertFalse(allocation_failure(RuntimeError('bad model output shape')))
        with patch('algorithms.face_detector.detect_rows',side_effect=RuntimeError('bad tensor')):
            with self.assertRaisesRegex(RuntimeError,'bad tensor'):
                detect_faces(np.zeros((40,60,3),np.uint8),'unused',rotations=(0,))

    def test_dark_face_is_rescued_only_with_geometric_confirmation(self):
        empty=(np.empty((0,5)),[])
        weak=(np.array([[50,50,150,150,.45]]),[[dict(source='B',score=.45)]])
        for box,expected in [([50,50,150,150],1),([200,50,280,150],0)]:
            confirmed=(np.array([[*box,.8]]),[[dict(source='B',score=.8)]])
            with patch('algorithms.face_detector.detect_rows',side_effect=[weak,empty,empty,empty,confirmed]) as raw:
                result=detect_faces(np.full((200,300,3),90,np.uint8),'unused')
            self.assertEqual(raw.call_count,5)
            self.assertEqual(len(result),expected)

    def test_qr_memory_retry_maps_coordinates_to_original_view(self):
        class Tensor:
            def detach(self):return self
            def cpu(self):return self
            def numpy(self):return np.array([[10.,20.,30.,40.,.9,0.]])
        result=[SimpleNamespace(boxes=SimpleNamespace(data=Tensor()))]
        calls=[]
        def predict(**kwargs):
            calls.append(kwargs)
            if len(calls)==1:raise MemoryError('allocation failure')
            return result
        image=np.zeros((800,1200,3),np.uint8)
        data,retries=_predict(SimpleNamespace(predict=predict),image)
        self.assertEqual(retries,1)
        self.assertEqual(calls[1]['imgsz'],320)
        h,w=calls[1]['source'].shape[:2]
        np.testing.assert_allclose(data[0,:4],[10*1200/w,20*800/h,30*1200/w,40*800/h])

    def test_qr_views_are_bounded_and_work_has_a_fixed_budget(self):
        shapes=[]
        def predict(model,view):
            shapes.append(view.shape)
            return np.empty((0,6)),0
        with patch('algorithms.qr_detector._load',return_value=object()), \
             patch('algorithms.qr_detector.model_path',return_value='unused'), \
             patch('algorithms.qr_detector._predict',side_effect=predict), \
             patch('algorithms.qr_detector.structural_anchors',return_value=[]):
            diagnostics={}
            result=detect_qr_codes(np.zeros((2400,3600,3),np.uint8),diagnostics)
        self.assertEqual(result,[])
        self.assertLessEqual(len(shapes),23)
        self.assertTrue(all(max(shape[:2])<=1280 for shape in shapes))
        self.assertLessEqual(diagnostics['windows'],10)

    def test_rescue_views_do_not_add_boundary_artifacts(self):
        calls=[]
        def predict(model,view):
            calls.append(view.shape)
            if len(calls)==1:return np.empty((0,6)),0
            h,w=view.shape[:2]
            return np.array([[0.,0.,float(w),float(h),.8,0.]]),0
        with patch('algorithms.qr_detector._load',return_value=object()), \
             patch('algorithms.qr_detector.model_path',return_value='unused'), \
             patch('algorithms.qr_detector._predict',side_effect=predict), \
             patch('algorithms.qr_detector.structural_anchors',return_value=[]):
            self.assertEqual(detect_qr_codes(np.zeros((500,800,3),np.uint8)),[])

    def test_source_specific_quality_gates(self):
        def region(a,b):
            return dict(detector_sources=[dict(source='A',score=a),dict(source='B',score=b)])
        self.assertFalse(reliable_face(region(.68,0)))
        self.assertFalse(reliable_face(region(0,.41)))
        self.assertTrue(reliable_face(region(.7,.5)))
        self.assertTrue(reliable_face(region(.95,0)))
        self.assertTrue(reliable_face(region(0,.8)))

    def test_tiny_texture_requires_strong_or_multiview_evidence(self):
        r=dict(bbox=[92,2,118,32],detector_sources=[dict(source='A',score=.832,rotation_degrees=0),
                dict(source='B',score=.842,rotation_degrees=0)])
        self.assertFalse(reliable_face(r))
        r['detector_sources'].append(dict(source='B',score=.75,rotation_degrees=90))
        self.assertTrue(reliable_face(r))

    def test_moderate_dark_confirmation_needs_both_original_and_gamma(self):
        r=dict(bbox=[50,50,150,150],detector_sources=[dict(source='B',score=.44,enhancement='gamma')])
        self.assertFalse(reliable_face(r))
        r['detector_sources'].append(dict(source='B',score=.48))
        self.assertTrue(reliable_face(r))

    def test_largest_anchor_preserves_first_confidence_and_source(self):
        small=face([20,20,80,70]);small['confidence']=.8
        small['detector_sources']=[dict(source='B',score=.8)]
        full=face([10,10,90,110])
        result=merge_duplicate_regions([small,full])[0]
        self.assertEqual(result['confidence'],.8)
        self.assertEqual(result['detector_sources'][0],small['detector_sources'][0])

    def test_tile_budget_and_edge_coverage(self):
        for w,h in ((800,533),(8000,6000),(20000,500)):
            windows=local_windows(w,h)
            self.assertLessEqual(len(windows),9)
            for x,y in ((0,0),(w-1,h-1),(w//2,h//2)):
                self.assertTrue(any(a<=x<c and b<=y<d for a,b,c,d in windows))


if __name__=='__main__':
    unittest.main()
