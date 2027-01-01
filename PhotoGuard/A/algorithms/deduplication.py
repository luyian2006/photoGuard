"""Conservative geometry grouping after inference, before IDs and redaction.

Raw model scores from different face models are not calibrated. Retain the
caller's face priority order. QR candidates temporarily use largest-first
anchors; output groups are ordered by earliest original member.
Compare against fixed anchors, never growing unions, to avoid chain merging a
crowd. The union box preserves every grouped candidate's redaction coverage.
"""
from copy import deepcopy

POLICY = "geometry-union-v4"


def _face_contained(a, b):
    """Merge a substantial occluded-face fragment, keeping tiny neighbors."""
    aw, ah, bw, bh = a[2]-a[0], a[3]-a[1], b[2]-b[0], b[3]-b[1]
    if min(aw, ah, bw, bh) <= 0:
        return False
    inter = max(0,min(a[2],b[2])-max(a[0],b[0])) * max(0,min(a[3],b[3])-max(a[1],b[1]))
    ratio = min(aw*ah,bw*bh)/max(aw*ah,bw*bh)
    return (ratio >= .22 and inter/min(aw*ah,bw*bh) >= .90
            and abs(a[0]+a[2]-b[0]-b[2])/2 <= .30*max(aw,bw)
            and abs(a[1]+a[3]-b[1]-b[3])/2 <= .35*max(ah,bh))


def _qr_contained(a, b):
    """A partial code may be off-center and much smaller than the full box."""
    aw, ah, bw, bh = a[2]-a[0], a[3]-a[1], b[2]-b[0], b[3]-b[1]
    if min(aw, ah, bw, bh) <= 0:
        return False
    area_a, area_b = aw*ah, bw*bh
    intersection = max(0,min(a[2],b[2])-max(a[0],b[0])) * max(0,min(a[3],b[3])-max(a[1],b[1]))
    # Bounds exclude tiny subpatterns and very elongated candidate boxes.
    return (min(area_a,area_b)/max(area_a,area_b) >= .15
            and .4 <= aw/ah <= 2.5 and .4 <= bw/bh <= 2.5
            and intersection/min(area_a,area_b) >= .90)


def _ambiguous_qr_anchor(anchor, regions, structural_anchors):
    """Don't let a broad candidate swallow two spatially separate code boxes."""
    area = (anchor[2]-anchor[0])*(anchor[3]-anchor[1])
    supported = [b for b in structural_anchors if _qr_contained(anchor,b)]
    if len(supported)>1:
        return True
    if len(supported)==1:
        b=supported[0]
        intersection=max(0,min(anchor[2],b[2])-max(anchor[0],b[0]))*max(0,min(anchor[3],b[3])-max(anchor[1],b[1]))
        if intersection/(area+(b[2]-b[0])*(b[3]-b[1])-intersection)>=.4:
            return False
    children = []
    for r in regions:
        b=r['bbox']; w,h=b[2]-b[0],b[3]-b[1]
        if (r['category']=='qr' and min(w,h)>0 and .6<=w/h<=1.67
                and .15*area<=w*h<=.8*area and _qr_contained(anchor,b)):
            children.append(b)
    for i,a in enumerate(children):
        for b in children[i+1:]:
            if a[2]<=b[0] or b[2]<=a[0] or a[3]<=b[1] or b[3]<=a[1]:
                return True
    return False


def _qr_support(box, structural_anchors):
    """Associate a candidate with one uniquely supported full-code geometry."""
    area=(box[2]-box[0])*(box[3]-box[1]); matches=[]
    if area<=0:
        return None
    cx,cy=(box[0]+box[2])/2,(box[1]+box[3])/2
    for index,b in enumerate(structural_anchors):
        other=(b[2]-b[0])*(b[3]-b[1])
        # A high-version QR can be predicted as many fragments below 10% of
        # the full area. Unique structural support, not fragment size, binds
        # them to one code; two independent anchors still stay separate.
        if other<=0 or not .002<=area/other<=3:
            continue
        intersection=max(0,min(box[2],b[2])-max(box[0],b[0]))*max(0,min(box[3],b[3])-max(box[1],b[1]))
        if (b[0]<=cx<=b[2] and b[1]<=cy<=b[3]
                and intersection/min(area,other)>=.75):
            matches.append(index)
    return matches[0] if len(matches)==1 else None


def _match(a, b, category):
    aw, ah = a[2] - a[0], a[3] - a[1]
    bw, bh = b[2] - b[0], b[3] - b[1]
    if min(aw, ah, bw, bh) <= 0:
        return False
    intersection = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1]))
    area_a, area_b = aw * ah, bw * bh
    iou = intersection / (area_a + area_b - intersection)
    ratio = min(area_a, area_b) / max(area_a, area_b)
    dx = abs(a[0] + a[2] - b[0] - b[2]) / 2
    dy = abs(a[1] + a[3] - b[1] - b[3]) / 2
    # QR predictions can be differently cropped parts of the same code. Faces
    # require closer centers to protect overlapping neighbors in crowded scenes.
    min_iou, max_offset, min_ratio = ((.50, .25, .50) if category == "face"
                                      else (.40, .35, .40))
    return (ratio >= min_ratio and dx <= max_offset * min(aw, bw)
            and dy <= max_offset * min(ah, bh)
            and (iou >= min_iou or intersection / min(area_a, area_b) >= .90))


def merge_duplicate_regions(regions, *, qr_structural_anchors=()):
    """Return new regions in input priority order; input regions are unchanged.

    Candidates match the earliest compatible fixed anchor in processing order. No cross-category
    grouping and no transitive connected-component merging. Call before IDs.
    """
    groups, anchors, priorities, ambiguous, supports = [], [], [], [], []
    # Full boxes anchor both categories. Preserve original output priority,
    # confidence and provenance even when the first candidate is a fragment.
    ordered = sorted(enumerate(regions), key=lambda item:
                     (item[1]['category'] == 'qr',
                      -((item[1]['bbox'][2]-item[1]['bbox'][0]) *
                        (item[1]['bbox'][3]-item[1]['bbox'][1]))
                      if item[1]['category'] in {'qr','face'} else item[0]))
    for priority, region in ordered:
        category = region["category"]
        box = region["bbox"]
        support=_qr_support(box,qr_structural_anchors) if category=='qr' else None
        match = next((i for i, anchor in enumerate(anchors)
                      if category in {"face", "qr"}
                      and category == groups[i]["category"]
                      and not (support is not None and supports[i] is not None and support!=supports[i])
                      and ((support is not None and support==supports[i])
                           or _match(anchor, box, category)
                           or (not ambiguous[i] and ((category == 'qr' and _qr_contained(anchor, box))
                               or (category == 'face' and _face_contained(anchor, box)))))), None)
        if match is None:
            groups.append(deepcopy(region))
            anchors.append(list(box))
            priorities.append(priority)
            ambiguous.append(category=='qr' and _ambiguous_qr_anchor(box,regions,qr_structural_anchors))
            supports.append(support)
            continue
        target = groups[match]
        earlier = priority < priorities[match]
        if earlier:
            target['confidence'] = region.get('confidence')
        priorities[match] = min(priorities[match], priority)
        old = target["bbox"]
        target["bbox"] = [min(old[0], box[0]), min(old[1], box[1]),
                          max(old[2], box[2]), max(old[3], box[3])]
        target["merged_candidates"] = target.get("merged_candidates", 1) + region.get("merged_candidates", 1)
        for key in ("detector_sources", "sources"):
            incoming=region.get(key, [])
            existing=target.get(key, [])
            combined=(incoming+existing) if earlier else (existing+incoming)
            if combined:
                target[key]=[]
                for source in combined:
                    if source not in target[key]:
                        target[key].append(deepcopy(source))
        if category == "qr":
            target.update(corners=[], geometry="bbox_fallback")
    return [groups[i] for i in sorted(range(len(groups)),key=lambda i:priorities[i])]
