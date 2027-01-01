"""Bounded QR finder geometry, including light-on-dark codes; no decoding."""
from itertools import combinations

import cv2
import numpy as np

from .inference_limits import bounded_image
from .regions import clip_bbox


def _quad(contour):
    perimeter = cv2.arcLength(contour, True)
    for tolerance in (.025,.04,.06):
        points = cv2.approxPolyDP(contour, tolerance*perimeter, True)
        if len(points)==4 and cv2.isContourConvex(points):
            return points.reshape(4, 2).astype(np.float32)
    return None


def _finders(gray):
    """Nested 7:5:3 rings with a common center, in either polarity."""
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    found = []
    for pixels in (binary, 255-binary):
        contours, hierarchy = cv2.findContours(pixels, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        if hierarchy is None:
            continue
        hierarchy = hierarchy[0]
        for index, outer in enumerate(contours):
            child = int(hierarchy[index][2])
            if child < 0:
                continue
            inner = int(hierarchy[child][2])
            if inner < 0:
                continue
            area = abs(cv2.contourArea(outer))
            if area < 20:
                continue
            hole = abs(cv2.contourArea(contours[child]))/area
            core = abs(cv2.contourArea(contours[inner]))/area
            if not (.28 <= hole <= .85 and .06 <= core <= .40):
                continue
            quad = _quad(outer)
            if quad is None:
                continue
            center = quad.mean(axis=0)
            lengths = np.linalg.norm(quad-np.roll(quad, 1, axis=0), axis=1)
            if min(lengths) < 3 or max(lengths)/min(lengths) > 6:
                continue
            core_quad = _quad(contours[inner])
            if core_quad is None or np.linalg.norm(core_quad.mean(axis=0)-center) > .25*max(lengths):
                continue
            if any(np.linalg.norm(center-f['center']) < .5*np.sqrt(area) for f in found):
                continue
            found.append(dict(center=center, quad=quad, area=area))
    return sorted(found, key=lambda f: -f['area'])[:48]


def _texture(gray, corners):
    target = np.array([[0,0],[255,0],[255,255],[0,255]], np.float32)
    matrix = cv2.getPerspectiveTransform(corners.astype(np.float32), target)
    patch = cv2.warpPerspective(gray, matrix, (256,256))
    _, binary = cv2.threshold(patch, 0, 1, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    # Text rows have long blank stripes; a QR matrix occupies both axes.
    occupied = min(float(np.mean((v>.12)&(v<.88)))
                   for v in (binary.mean(0),binary.mean(1)))
    transitions = min(float(np.median(np.count_nonzero(np.diff(binary.astype(np.int8),axis=a),axis=a)))
                      for a in (0,1))
    return occupied >= .72 and transitions >= 7


def _grid_evidence(gray,corners,modules):
    """Check QR finder cells and both alternating timing lines, in either polarity."""
    size=modules*4
    target=np.array([[0,0],[size,0],[size,size],[0,size]],np.float32)
    transform=cv2.getPerspectiveTransform(corners.astype(np.float32),target)
    pixels=cv2.warpPerspective(gray,transform,(size,size))
    grid=pixels[2::4,2::4]
    threshold,_=cv2.threshold(grid,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)
    dark=grid<=threshold
    expected=np.zeros((7,7),bool)
    expected[0,:]=expected[-1,:]=True
    expected[:,0]=expected[:,-1]=True
    expected[2:5,2:5]=True
    finder=[dark[:7,:7],dark[:7,-7:],dark[-7:,:7]]
    polarity=np.mean([np.mean(f==expected) for f in finder])>=.5
    if not polarity:
        dark=~dark
        finder=[dark[:7,:7],dark[:7,-7:],dark[-7:,:7]]
    finder_quality=min(float(np.mean(f==expected)) for f in finder)
    if finder_quality<.72:
        return False
    expected_timing=np.arange(8,modules-8)%2==0
    timing=[dark[6,8:modules-8],dark[8:modules-8,6]]
    quality=[float(np.mean(line==expected_timing)) for line in timing]
    if min(quality)>=.7:
        return True
    # Under strong foreshortening one timing line may approach pixel width.
    # Require near-perfect finder cells and a clear second timing line before
    # tolerating that loss; ordinary nested text cannot use this path.
    u,v=corners[1]-corners[0],corners[3]-corners[0]
    skew=abs(float(np.dot(u,v)/max(1e-9,np.linalg.norm(u)*np.linalg.norm(v))))
    return skew>.7 and finder_quality>=.9 and min(quality)>=.55 and max(quality)>=.85


def _projective_corners(a,b,c,u,v,gray):
    """Fit all twelve finder vertices, checking the known QR module lattice."""
    inv = np.linalg.inv(np.column_stack((u,v)))
    observed = []
    signs = np.array([[-1,-1],[1,-1],[1,1],[-1,1]])
    for finder in (a,b,c):
        coords = (finder['quad']-finder['center'])@inv.T
        order = np.argmax(coords@signs.T,axis=0)
        if len(set(order)) != 4:
            return None
        observed.extend(finder['quad'][order])
    observed = np.array(observed,np.float32)
    solutions = []
    for modules in range(21,178,4):
        n = modules
        lattice = np.array([[0,0],[7,0],[7,7],[0,7],
                            [n-7,0],[n,0],[n,7],[n-7,7],
                            [0,n-7],[7,n-7],[7,n],[0,n]],np.float32)
        transform,_ = cv2.findHomography(lattice,observed,method=0)
        if transform is None or not np.isfinite(transform).all():
            continue
        prediction = cv2.perspectiveTransform(lattice[None],transform)[0]
        error = float(np.sqrt(np.mean(np.sum((prediction-observed)**2,axis=1))))
        outer = np.array([[0,0],[n,0],[n,n],[0,n]],np.float32)
        corners = cv2.perspectiveTransform(outer[None],transform)[0]
        solutions.append((error,corners,n))
    tolerance=.18*np.sqrt(min(f['area'] for f in (a,b,c)))
    for error,corners,n in sorted(solutions,key=lambda s:s[0])[:3]:
        if error>tolerance:
            break
        if (np.isfinite(corners).all() and cv2.isContourConvex(corners)
                and _grid_evidence(gray,corners,n)):
            return corners
    return None


def finder_anchors(image):
    """Recover full-code envelopes from three similarly sized finder squares.

    Twelve finder vertices fit a projective QR lattice. A rectified matrix check
    prevents three nested letters/logos from creating a new privacy region.
    Multiple scales retain tiny finders on high-version printed codes.
    """
    h,w = image.shape[:2]
    boxes = []
    for limit in (640,1280):
        view = bounded_image(image,limit)
        if limit==1280 and max(h,w)<640:
            # Small inverted finders may have only a one-pixel ring. Linear
            # resampling stabilizes contour hierarchy without unbounded blobs.
            factor=min(2,1280/max(h,w))
            view=cv2.resize(image,(round(w*factor),round(h*factor)))
        gray = cv2.cvtColor(view,cv2.COLOR_BGR2GRAY)
        finders = []
        variants = [gray] + [cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                    cv2.THRESH_BINARY,block,3) for block in (15,31)]
        for variant in variants:
            for finder in _finders(variant):
                if not any(np.linalg.norm(finder['center']-other['center']) < .5*np.sqrt(finder['area'])
                           for other in finders):
                    finders.append(finder)
        finders=sorted(finders,key=lambda f:-f['area'])[:24]
        fits=0
        for triple in combinations(finders,3):
            areas = [f['area'] for f in triple]
            if max(areas)/min(areas) > 4:
                continue
            for origin in range(3):
                a,b,c = [triple[i] for i in (origin,(origin+1)%3,(origin+2)%3)]
                u,v = b['center']-a['center'],c['center']-a['center']
                nu,nv = np.linalg.norm(u),np.linalg.norm(v)
                if min(nu,nv) < 1.5*np.sqrt(max(areas)) or not .18 <= nu/nv <= 5.5:
                    continue
                # Strong perspective can make the nominal right angle acute.
                # The 12-vertex projective fit is the actual geometry test.
                if abs(float(np.dot(u,v)/(nu*nv))) > .94:
                    continue
                if abs(np.linalg.det(np.column_stack((u,v)))) < 1:
                    continue
                if fits>=96:
                    break
                fits+=1
                corners = _projective_corners(a,b,c,u,v,gray)
                if corners is None:
                    continue
                vh,vw = view.shape[:2]
                if (corners.min(0)<[-.1*vw,-.1*vh]).any() or (corners.max(0)>[1.1*vw,1.1*vh]).any():
                    continue
                if not _texture(gray,corners):
                    continue
                # All finder centers must be near three distinct outer corners.
                lo,hi = corners.min(0),corners.max(0)
                box = clip_bbox(lo[0]*w/vw,lo[1]*h/vh,hi[0]*w/vw,hi[1]*h/vh,w,h)
                if box not in boxes:
                    boxes.append(box)
        if max(h,w) <= limit and not (limit==640 and max(h,w)<640):
            break
    return boxes
