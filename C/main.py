from contextlib import asynccontextmanager
import json

if __package__:
    from . import text_api
else:
    import text_api
from math import isfinite
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


web_dir = Path(__file__).resolve().parent / "web"
mock_file = web_dir.parent / "mock" / "detections.json"


@asynccontextmanager
async def lifespan(app):
    try:
        yield
    finally:
        text_api.worker.close()


app = FastAPI(title="PhotoGuard C", lifespan=lifespan)
app.include_router(text_api.router)
app.mount("/static", StaticFiles(directory=web_dir), name="static")


@app.get("/", response_class=FileResponse)
def home() -> FileResponse:
    return FileResponse(web_dir / "index.html", media_type="text/html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def valid_qr_corners(corners: Any) -> bool:
    if not isinstance(corners, list) or len(corners) != 4:
        return False

    if not all(
        isinstance(point, list)
        and len(point) == 2
        and all(type(value) in (int, float) and isfinite(value) for value in point)
        for point in corners
    ):
        return False

    if len({tuple(point) for point in corners}) != 4:
        return False

    def turn(first: list, second: list, third: list) -> float:
        return (second[0] - first[0]) * (third[1] - first[1]) - (
            second[1] - first[1]
        ) * (third[0] - first[0])

    a, b, c, d = corners
    abc, bcd, cda, dab = turn(a, b, c), turn(b, c, d), turn(c, d, a), turn(d, a, b)
    if 0 in (abc, bcd, cda, dab):
        return False

    ab_crosses_cd = abc * dab < 0 and bcd * cda < 0
    bc_crosses_da = bcd * abc < 0 and cda * dab < 0
    return not (ab_crosses_cd or bc_crosses_da)


@app.get("/api/mock/detections")
def mock_detections() -> dict[str, Any]:
    with mock_file.open(encoding="utf-8") as file:
        mock = json.load(file)

    detections = []
    for region in mock["detections"]:
        fields = ("id", "category", "bbox")
        if region["category"] == "text":
            fields += ("text", "detectionType", "matchReason")
        else:
            fields += ("confidence",)
            if region["category"] == "qr" and valid_qr_corners(region.get("corners")):
                fields += ("corners",)
        detections.append({field: region[field] for field in fields})

    return {"image": mock["image"], "detections": detections}
