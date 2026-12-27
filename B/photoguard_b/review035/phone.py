"""Exploratory add-on for formatted North American numbers."""

import re
import unicodedata

PHONE = re.compile(
    r"^\s*\d{10}\s*$|(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)\s*|\d{3}[ .-])\d{3}[ .-]\d{4}(?!\d)"
)


def supplement(page):
    ds = list(page["display"]["detections"])
    used = {d["id"] for d in ds}
    for row in page["regions"]:
        if row["id"] not in used and PHONE.search(
            unicodedata.normalize("NFKC", row["text"])
        ):
            ds.append(
                dict(
                    id=row["id"],
                    bbox=row["bbox"],
                    text=row["text"],
                    category="text",
                    detectionType="疑似电话或编号",
                    matchReason="疑似电话或十位编号，请复核",
                )
            )
    return dict(page, display=dict(page["display"], detections=ds))
