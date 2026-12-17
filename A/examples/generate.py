"""Original geometric faces and QR payloads with no private information."""
from pathlib import Path
import cv2,numpy as np,qrcode
from PIL import Image
HERE=Path(__file__).resolve().parent
def save(name,image):
    Image.fromarray(image[:,:,::-1]).save(HERE/name)
def face():
    a=np.full((320,260,3),245,np.uint8)
    cv2.ellipse(a,(130,160),(95,135),0,0,360,(165,195,225),-1)
    cv2.ellipse(a,(130,50),(92,36),0,170,370,(40,45,55),-1)
    for x in [91,169]:
        cv2.ellipse(a,(x,128),(21,10),0,0,360,(250,250,250),-1)
        cv2.circle(a,(x,128),9,(65,75,75),-1);cv2.circle(a,(x,128),4,(0,0,0),-1)
        cv2.ellipse(a,(x,108),(25,7),0,185,350,(55,55,65),3)
    cv2.line(a,(130,135),(117,186),(110,135,165),3)
    cv2.ellipse(a,(132,186),(15,7),0,0,180,(100,120,150),2)
    cv2.ellipse(a,(130,224),(34,12),0,0,180,(75,75,150),4)
    return a
def main():
    f=face();save('face.png',f)
    qr=np.asarray(qrcode.make('PhotoGuard public synthetic demo 2026; no personal data').convert('RGB'))[:,:,::-1].copy()
    save('qr_fullframe_failure.png',qr)
    qcanvas=np.full((640,640,3),255,np.uint8)
    small=cv2.resize(qr,(300,300),interpolation=cv2.INTER_NEAREST)
    qcanvas[170:470,170:470]=small
    save('qr.png',qcanvas)
    a=np.full((640,900,3),255,np.uint8);a[30:350,25:285]=f
    a[100:100+qr.shape[0],450:450+qr.shape[1]]=qr
    save('mixed.png',a)
    b=np.full((720,1000,3),255,np.uint8)
    b[0:320,0:260]=f;b[380:700,280:540]=f
    for x,y,size in [(650,50,280),(900,600,80),(640,450,130)]:
        b[y:y+size,x:x+size]=cv2.resize(qr,(size,size),interpolation=cv2.INTER_NEAREST)
    b[525:555,300:520]=128
    save('multi_small_edge_occluded.png',b)
    save('blank.png',np.full((240,320,3),255,np.uint8))
    im=Image.fromarray(a[:,:,::-1]);exif=Image.Exif();exif[274]=6;im.save(HERE/'exif.jpg',exif=exif)
if __name__=='__main__':main()
