import unittest
from unittest.mock import patch

import cv2
import numpy as np

from algorithms.qr_evidence import candidate_evidence, finder_evidence
from algorithms.qr_detector import detect_qr_codes


def proposal(box, score=.04):
    return dict(bbox=box,sources=[dict(score=score,source='full_image')])


def finder(image,x,y,module=5):
    cells=np.ones((7,7),np.uint8)*255
    cells[0,:]=cells[-1,:]=0
    cells[:,0]=cells[:,-1]=0
    cells[2:5,2:5]=0
    pattern=cv2.resize(cells,(7*module,7*module),interpolation=cv2.INTER_NEAREST)
    image[y:y+7*module,x:x+7*module]=pattern[:,:,None]


class QRTextEvidence(unittest.TestCase):
    def test_two_visible_finders_protect_a_weak_occluded_proposal(self):
        image=np.full((180,180,3),255,np.uint8)
        finder(image,15,15)
        finder(image,125,15)
        for angle in range(4):
            evidence=candidate_evidence(np.ascontiguousarray(np.rot90(image,angle)),proposal([10,10,165,165]))
            self.assertTrue(evidence['accepted'])
            self.assertEqual(evidence['reason'],'finder_pair')

    def test_one_nested_glyph_without_matrix_texture_is_rejected(self):
        image=np.full((180,180,3),255,np.uint8)
        finder(image,65,65)
        evidence=candidate_evidence(image,proposal([10,10,165,165]))
        self.assertFalse(evidence['accepted'])
        self.assertEqual(evidence['finder_count'],1)

    def test_repeated_weak_views_do_not_override_missing_structure(self):
        image=np.full((120,120,3),255,np.uint8)
        region=proposal([20,20,90,90],.3)
        region['sources']*=20
        self.assertFalse(candidate_evidence(image,region)['accepted'])

    def test_high_score_alone_cannot_bypass_structure(self):
        image=np.zeros((120,120,3),np.uint8)
        for score in (.5,.68,.8,.99):
            self.assertFalse(candidate_evidence(image,proposal([20,20,90,90],score))['accepted'])

    def test_subpixel_finders_require_all_directions_and_local_scale(self):
        image=np.zeros((120,120,3),np.uint8)
        sources=[dict(source='full_image',score=.04,rotation_degrees=a) for a in (0,90,180,270)]
        region=dict(bbox=[10,10,26,26],sources=sources)
        self.assertFalse(candidate_evidence(image,region)['accepted'])
        sources.append(dict(source='local_crop',score=.11))
        self.assertEqual(candidate_evidence(image,region)['reason'],'tiny_multiscale')
        sources.pop(0)
        self.assertFalse(candidate_evidence(image,region)['accepted'])

    def test_color_allocations_are_bounded_on_a_large_photo(self):
        image=np.zeros((1200,1800,3),np.uint8)
        shapes=[]
        convert=cv2.cvtColor
        def record(pixels,*args,**kwargs):
            shapes.append(pixels.shape)
            return convert(pixels,*args,**kwargs)
        with patch('algorithms.qr_evidence.cv2.cvtColor',side_effect=record):
            self.assertFalse(candidate_evidence(image,proposal([0,0,1800,1200]))['accepted'])
        self.assertTrue(shapes)
        self.assertTrue(all(max(shape[:2])<=640 for shape in shapes))

    def test_rejected_text_never_reaches_privacy_expansion(self):
        image=np.full((160,160,3),255,np.uint8)
        row=np.array([[40,40,100,100,.1,0.]])
        with patch('algorithms.qr_detector._load',return_value=object()), \
             patch('algorithms.qr_detector.model_path',return_value='unused'), \
             patch('algorithms.qr_detector._predict',return_value=(row,0)), \
             patch('algorithms.qr_detector.structural_anchors',return_value=[]), \
             patch('algorithms.qr_detector._cover_fragment') as expand:
            diagnostics={}
            result=detect_qr_codes(image,diagnostics)
        self.assertEqual(result,[])
        expand.assert_not_called()
        self.assertGreater(diagnostics['candidates_rejected'],0)
        self.assertEqual(diagnostics['candidates_after_evidence'],0)
        self.assertTrue(all(r['max_model_score']==.1 for r in diagnostics['candidate_audit']))


if __name__=='__main__':
    unittest.main()
