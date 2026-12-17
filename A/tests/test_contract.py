import copy,json,tempfile,unittest
from pathlib import Path
import cv2,numpy as np
from PIL import Image
from algorithms.image_io import read_image,save_image,save_mask
from algorithms.regions import assign_ids
from algorithms.masks import build_mask,region_mask
from algorithms.redaction import redact
from algorithms.visualization import draw_regions
from algorithms.face_detector import detect_faces
from algorithms.qr_detector import detect_qr_codes
from demo import parse_selection
class Contract(unittest.TestCase):
    def setUp(self):
        self.im=np.random.default_rng(3).integers(0,256,(40,60,3),dtype=np.uint8)
        self.rs=[dict(id='F001',category='face',bbox=[0,0,10,10],confidence=.7),dict(id='Q001',category='qr',bbox=[30,20,60,40],confidence=None,corners=[])]
    def test_ids(self):
        raw=[dict(category='face',bbox=b,confidence=.5) for b in [[20,20,30,30],[0,0,10,10]]];before=copy.deepcopy(raw)
        out=assign_ids(raw,'F');self.assertEqual(raw,before);self.assertEqual(out[0]['bbox'],[0,0,10,10]);self.assertEqual([r['id'] for r in out],['F001','F002']);self.assertIsNot(out[0],raw[1])
    def test_selection(self):
        self.assertEqual(parse_selection('all',self.rs),['F001','Q001']);self.assertEqual(parse_selection('none',self.rs),[]);self.assertEqual(parse_selection('q001,Q001',self.rs),['Q001'])
        for s in ['', 'F099', 'F001,']:
            with self.assertRaises(ValueError):parse_selection(s,self.rs)
    def test_overlap(self):
        rs=self.rs+[dict(self.rs[0],id='F002',bbox=[5,5,20,20])]
        with self.assertRaises(ValueError):build_mask(self.im.shape,rs,['F001'])
        self.assertGreater(build_mask(self.im.shape,rs,['F001','F002']).sum(),0)
    def test_protected(self):
        m=build_mask(self.im.shape,self.rs,['F001'],30);self.assertFalse(m[20:40,30:60].any())
    def test_rectangle_fallback(self):
        self.assertEqual(np.count_nonzero(region_mask(self.im.shape,self.rs[1])),600)
        q=dict(self.rs[1],corners=[[float('nan'),0]]*4);self.assertEqual(np.count_nonzero(region_mask(self.im.shape,q)),600)
    def test_polygon(self):
        q=dict(self.rs[1],corners=[[30.,20.],[50.,20.],[50.,30.],[30.,30.]])
        self.assertGreater(region_mask(self.im.shape,q).sum(),0)
    def test_parameters(self):
        for e in [-1,101,1.5]:
            with self.assertRaises(ValueError):build_mask(self.im.shape,self.rs,[],e)
        with self.assertRaises(ValueError):build_mask(self.im.shape,self.rs,['F099'])
        for method,strength in [('invalid',60),('solid',0),('blur',101)]:
            with self.assertRaises(ValueError):redact(self.im,np.zeros((40,60),np.uint8),method,strength)
    def test_all_methods(self):
        before=self.im.copy()
        for choice in [[],['F001'],['F001','Q001']]:
            for method in ['solid','mosaic','blur']:
                m=build_mask(self.im.shape,self.rs,choice);out=redact(self.im,m,method)
                self.assertEqual(out.shape,self.im.shape);np.testing.assert_array_equal(out[m==0],self.im[m==0]);np.testing.assert_array_equal(self.im,before)
    def test_export(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'out.png';save_image(p,self.im);np.testing.assert_array_equal(read_image(p),self.im)
            save_mask(Path(td)/'mask.png',build_mask(self.im.shape,self.rs,[]))
            self.assertEqual(Image.open(p).format,'PNG');self.assertFalse(Image.open(p).getexif())
    def test_exif(self):
        im=read_image('examples/exif.jpg');self.assertEqual(im.shape,(900,640,3));self.assertEqual(im.dtype,np.uint8)
    def test_bad_image(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bad.png';p.write_bytes(b'broken')
            with self.assertRaises(OSError):read_image(p)
    def test_missing_model(self):
        with self.assertRaises(FileNotFoundError):detect_faces(self.im,'absent.onnx')
    def test_qr_missing_model(self):
        from unittest.mock import patch
        with patch.dict('os.environ',{'PHOTOGUARD_QR_MODEL':'absent.pt'}):
            with self.assertRaises(FileNotFoundError):detect_qr_codes(self.im)
    def test_output_collision(self):
        from demo import run
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'preview.png';save_image(p,self.im);before=p.read_bytes()
            with self.assertRaises(ValueError):run(p,td)
            self.assertEqual(before,p.read_bytes())
    def test_corrupt_model(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bad.onnx';p.write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError,'SHA256'):detect_faces(self.im,p)
    def test_invalid_image(self):
        with self.assertRaises(ValueError):detect_qr_codes(np.zeros((10,10),np.uint8))
    def test_preview(self):
        before=self.im.copy();out=draw_regions(self.im,self.rs);np.testing.assert_array_equal(self.im,before);self.assertFalse(np.array_equal(out,before))
if __name__=='__main__':unittest.main(verbosity=2)
