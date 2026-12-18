"""Conservative geometry grouping after inference, before IDs and redaction.

Raw model scores from different face models are not calibrated. Retain the
caller's priority order (YuNet then SCRFD, each score sorted; YOLO score sorted).
Compare against fixed anchors, never growing unions, to avoid chain merging a
crowd. The union box preserves every grouped candidate's redaction coverage.
"""
from copy import deepcopy

POLICY = "geometry-union-v1"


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


def merge_duplicate_regions(regions):
    """Return new regions in input priority order; input regions are unchanged.

    Candidates match the earliest compatible fixed anchor. No cross-category
    grouping and no transitive connected-component merging. Call before IDs.
    """
    groups, anchors = [], []
    for region in regions:
        category = region["category"]
        box = region["bbox"]
        match = next((i for i, anchor in enumerate(anchors)
                      if category in {"face", "qr"}
                      and category == groups[i]["category"]
                      and _match(anchor, box, category)), None)
        if match is None:
            groups.append(deepcopy(region))
            anchors.append(list(box))
            continue
        target = groups[match]
        old = target["bbox"]
        target["bbox"] = [min(old[0], box[0]), min(old[1], box[1]),
                          max(old[2], box[2]), max(old[3], box[3])]
        target["merged_candidates"] = target.get("merged_candidates", 1) + region.get("merged_candidates", 1)
        for key in ("detector_sources", "sources"):
            for source in region.get(key, []):
                if source not in target.setdefault(key, []):
                    target[key].append(deepcopy(source))
        if category == "qr":
            target.update(corners=[], geometry="bbox_fallback")
    return groups
