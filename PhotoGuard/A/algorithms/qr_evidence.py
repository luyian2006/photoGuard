"""Bounded, payload-free evidence for distinguishing QR proposals from text."""
import cv2
import numpy as np


def _bounded_gray(pixels, side):
    h,w = pixels.shape[:2]
    if max(h,w)>side:
        factor = side/max(h,w)
        pixels = cv2.resize(pixels,(max(1,round(w*factor)),max(1,round(h*factor))),
                            interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(pixels,cv2.COLOR_BGR2GRAY)


def finder_evidence(image, bbox):
    """Count separated dark/light/dark square nests near a proposal.

    This is supporting evidence, not a QR decoder or a guarantee of validity.
    Work is capped at 320 pixels on the long side, even on large photos.
    """
    h, w = image.shape[:2]
    x1, y1, x2, y2 = bbox
    margin = max(3, round(.08*max(x2-x1, y2-y1)))
    crop = image[max(0,y1-margin):min(h,y2+margin),
                 max(0,x1-margin):min(w,x2+margin)]
    if not crop.size:
        return dict(finder_count=0)
    gray = _bounded_gray(crop,320)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    centers = []
    if hierarchy is not None:
        hierarchy = hierarchy[0]
        for index, outer in enumerate(contours):
            child = int(hierarchy[index][2])
            if child < 0:
                continue
            inner = int(hierarchy[child][2])
            if inner < 0:
                continue
            area = abs(cv2.contourArea(outer))
            if area < 16:
                continue
            rect = cv2.minAreaRect(outer)
            rw, rh = rect[1]
            if min(rw, rh) < 3 or not .55 <= rw/rh <= 1.82 or area/(rw*rh) < .65:
                continue
            hole = abs(cv2.contourArea(contours[child]))/area
            core = abs(cv2.contourArea(contours[inner]))/area
            if not (.25 <= hole <= .90 and .055 <= core <= .42):
                continue
            center = np.array(rect[0])
            inner_center = np.array(cv2.minAreaRect(contours[inner])[0])
            if np.linalg.norm(center-inner_center) > .22*max(rw,rh):
                continue
            side = max(rw,rh)
            if not any(np.linalg.norm(center-c) < .6*max(side,s) for c,s in centers):
                centers.append((center, side))
    # A pair must be separated by more than a single glyph width. Adjacent
    # nested Chinese glyphs must not automatically count as QR corner evidence.
    pair = any(.45 <= a_side/b_side <= 2.22 and
               np.linalg.norm(a-b) >= 1.5*max(a_side,b_side)
               for i,(a,a_side) in enumerate(centers) for b,b_side in centers[i+1:])
    return dict(finder_count=len(centers), separated_finder_pair=bool(pair))


def _matrix_texture(image, bbox):
    x1,y1,x2,y2 = bbox
    gray = _bounded_gray(image[y1:y2,x1:x2],320)
    gray = cv2.createCLAHE(clipLimit=3.,tileGridSize=(8,8)).apply(gray)
    _, binary = cv2.threshold(gray,0,1,cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    rows,cols = binary.mean(axis=1),binary.mean(axis=0)
    occupied = [float(np.mean((v>.1)&(v<.9))) for v in (rows,cols)]
    transitions = [float(np.median(np.count_nonzero(binary[:,1:]!=binary[:,:-1],axis=1))),
                   float(np.median(np.count_nonzero(binary[1:,:]!=binary[:-1,:],axis=0)))]
    # A weak detector box may cut through a finder. Use bounded context for
    # topology while measuring matrix texture strictly inside the proposal.
    h,w = image.shape[:2]
    margin = round(.2*max(x2-x1,y2-y1))
    ox,oy = max(0,x1-margin),max(0,y1-margin)
    context = image[oy:min(h,y2+margin),ox:min(w,x2+margin)]
    ch,cw = context.shape[:2]
    context = _bounded_gray(context,640)
    context = cv2.createCLAHE(clipLimit=3.,tileGridSize=(8,8)).apply(context)
    enhanced = cv2.cvtColor(context,cv2.COLOR_GRAY2BGR)
    sx,sy = context.shape[1]/cw,context.shape[0]/ch
    finder = finder_evidence(enhanced,[round((x1-ox)*sx),round((y1-oy)*sy),
                                     round((x2-ox)*sx),round((y2-oy)*sy)])
    return dict(occupied_axes=occupied, median_transitions=transitions,
                enhanced_finder_count=finder['finder_count'])


def candidate_evidence(image, region):
    """Audit a merged proposal before any privacy coverage expansion.

    Every model proposal needs image structure, including scores above .5.
    Weak proposals require two separated nested finders. One-finder rescue
    additionally requires dense two-dimensional matrix texture, not repeated
    detections in correlated rotations/crops. No OCR or decoding is used.
    """
    sources = region.get('sources',[])
    score = max((s.get('score',0.) for s in sources),default=0.)
    evidence = dict(max_model_score=float(score),policy='qr-text-evidence-v2')
    if any(s.get('method')=='finder_triplet' for s in sources):
        return dict(evidence,accepted=True,reason='structural_anchor')
    box = region['bbox']
    bw,bh = box[2]-box[0],box[3]-box[1]
    # At <=24px, finder topology may be subpixel. Keep a narrowly scoped
    # fallback only with all four original directions AND local scale support.
    directions={s.get('rotation_degrees',0) for s in sources
                if s.get('source')=='full_image' and not s.get('contrast_enhanced')}
    local_score=max((s.get('score',0.) for s in sources if s.get('source')=='local_crop'),default=0.)
    if (0 < max(bw,bh)<=24 and .7<=bw/bh<=1/.7 and
            directions=={0,90,180,270} and local_score>=.1):
        return dict(evidence,accepted=True,reason='tiny_multiscale',original_directions=4,
                    local_model_score=float(local_score))
    evidence.update(finder_evidence(image,box))
    if evidence.get('separated_finder_pair',False):
        return dict(evidence,accepted=True,reason='finder_pair')
    # 16-48px codes lose contour topology during sampling but still contain a
    # dense two-axis matrix. Audit that texture for strong small proposals too.
    if (min(bw,bh)>=48 or (min(bw,bh)>=16 and score>=.5)) and .4<=bw/bh<=2.5:
        evidence.update(_matrix_texture(image,box))
        if (evidence['enhanced_finder_count']>=1 and
                min(evidence['occupied_axes'])>=.8 and min(evidence['median_transitions'])>=10):
            return dict(evidence,accepted=True,reason='finder_and_matrix')
        strong=(score>=.85 or (score>=.5 and max(bw,bh)<=48 and .7<=bw/bh<=1/.7))
        if (strong and min(evidence['occupied_axes'])>=.8
                and min(evidence['median_transitions'])>=10):
            return dict(evidence,accepted=True,reason='strong_matrix')
    return dict(evidence,accepted=False,reason='insufficient_qr_evidence')
