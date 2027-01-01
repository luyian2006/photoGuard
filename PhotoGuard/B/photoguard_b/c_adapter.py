"""Pure mapping to C's display contract; does not import OCR or Web code."""
from copy import deepcopy

LABELS = {
    "phone": "手机号", "email": "电子邮箱", "student_id": "学号",
    "person_name": "姓名", "address": "地址", "id_number": "证件号码",
    "bank_account": "银行卡／账户", "other_sensitive": "其他敏感文字",
}


def to_c_display(regions, width, height, *, sensitive_only=True):
    """Keep B IDs/coordinates. Ordinary text is omitted by default.

    detectionType/matchReason are display strings; original hits remain on B
    results. confidence is recognition confidence, never privacy probability.
    """
    if type(width) is not int or type(height) is not int or min(width, height) <= 0:
        raise ValueError("Expected positive integer original image dimensions")
    detections = []
    seen = set()
    for region in regions:
        if region["category"] != "text" or region["id"] in seen:
            raise ValueError("Expected text regions with unique image-local IDs")
        seen.add(region["id"])
        hits = region["hits"]
        if sensitive_only and not hits:
            continue
        bbox = region["bbox"]
        if (len(bbox) != 4 or any(type(v) is not int for v in bbox)
                or not (0 <= bbox[0] < bbox[2] <= width and 0 <= bbox[1] < bbox[3] <= height)):
            raise ValueError("Invalid original-coordinate half-open bbox")
        types = list(dict.fromkeys(LABELS[h["category"]] for h in hits))
        reasons = list(dict.fromkeys(h["reason"] for h in hits))
        item = {key: deepcopy(region[key]) for key in ("id", "category", "bbox", "text")}
        item.update(detectionType="、".join(types) or None,
                    matchReason="；".join(reasons) or None)
        # Existing C v1 displays bbox only. Polygon stays on the raw B region
        # for a later mask adapter; do not silently turn it into A's qr schema.
        detections.append(item)
    return {"image": {"width": width, "height": height}, "detections": detections}
