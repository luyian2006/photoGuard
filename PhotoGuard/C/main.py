import json
import asyncio
from html import escape
import os
import hashlib
from contextlib import asynccontextmanager, suppress
from math import isfinite
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from starlette.requests import ClientDisconnect

if __package__:
    from . import vision
else:
    import vision


web_dir = Path(__file__).resolve().parent / "web"
mock_file = web_dir.parent / "mock" / "detections.json"


@asynccontextmanager
async def lifespan(app):
    async def cleanup():
        while True:
            await asyncio.sleep(60)
            vision.sweep()

    task = asyncio.create_task(cleanup())
    warmup = None
    if os.getenv("PHOTOGUARD_FAST_LOCAL") == "1":
        warmup = asyncio.create_task(compute(vision.warm_local))
    app.state.warmup = warmup
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        if warmup is not None:
            await warmup
        await run_in_threadpool(vision.close_text)


app = FastAPI(title="PhotoGuard C", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=web_dir), name="static")


def text_profile() -> str:
    mode = os.getenv("PHOTOGUARD_B_CONTEXT", "7")
    if mode == "v2" or os.getenv("PHOTOGUARD_B_LINEAR_MODEL") == "":
        return "v2"
    if mode != "7":
        return f"context-{mode}" if mode in ("","0","1","2","3","4","5","6") else "unknown"
    profile = os.getenv("PHOTOGUARD_B_PROFILE", "049D")
    return {"017":"017","035D":"D035","044D":"D044","045D":"D045","049D":"D049"}.get(profile,"unknown")


def warming():
    task = getattr(app.state, "warmup", None)
    return task is not None and not task.done()


@app.get("/", response_class=HTMLResponse)
def home() -> HTMLResponse:
    template = (web_dir / "index.html").read_text("utf8")
    revision = hashlib.sha256((web_dir / "app.js").read_bytes()).hexdigest()[:16]
    content = template.replace("{{TEXT_PROFILE}}", escape(text_profile())).replace("{{APP_JS_VERSION}}", revision)
    content = content.replace("{{WARMUP}}", "" if warming() else "hidden")
    return HTMLResponse(content, headers={"Cache-Control": "no-cache"})


@app.get("/health")
def health() -> dict[str, str]:
    result = {"status": "ok", "text_profile": text_profile()}
    if vision.recognition_acceleration_enabled():
        result["ocr_backend"] = vision.ocr_backend()
    if warming():
        result["models"] = "loading"
    return result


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

    return {"image": mock["image"], "detections": display_regions(mock["detections"])}


def display_regions(regions):
    detections = []
    for region in regions:
        fields = ("id", "category", "bbox")
        if region["category"] == "text":
            fields += ("text", "detectionType", "matchReason")
            if region.get("corners"):
                fields += ("corners",)
        else:
            fields += ("confidence",)
            if region.get("merged_candidates", 1) > 1:
                fields += ("merged_candidates",)
            if region["category"] == "qr" and valid_qr_corners(region.get("corners")):
                fields += ("corners",)
        detections.append({field: region[field] for field in fields})

    return detections


B_SAMPLES = {"candidate", "mixed", "separate_name", "ordinary", "no_text"}


@app.get("/api/mock/text/{name}")
def text_example(name: str):
    if name not in B_SAMPLES:
        raise HTTPException(404, "文字样例不存在。")
    try:
        from photoguard_b.mock import load_case, FIXTURES
        case = load_case(name)
        image = case["display"]["image"]
        raw = case["regions"]
        rows = vision.text_candidates(raw, image["width"], image["height"])
        svg = (FIXTURES / (name + ".svg")).read_text("utf-8")
        return {"source": "mock", "image": image, "svg": svg,
                "detections": display_regions(rows),
                "text_detection": "ready" if rows else "ordinary" if raw else "no_text"}
    except (ImportError, OSError, ValueError, KeyError, TypeError):
        raise HTTPException(503, "B 文字样例未就绪。") from None


@app.get("/api/examples/{name}")
def example(name: str):
    return FileResponse(vision.example_path(name))


MAX_BYTES = 20 * 1024 * 1024
_slots = asyncio.BoundedSemaphore(2)
# One image in computation, one queued. Static routes stay responsive.
_compute = asyncio.Lock()


@asynccontextmanager
async def image_job(request: Request):
    # Reserve space before buffering. Keep health and static routes independent.
    if _slots.locked():
        raise HTTPException(429, "正在处理其他图片，请稍后重试。", headers={"Retry-After": "2"})
    async with _slots:
        try:
            body = await asyncio.wait_for(image_body(request), timeout=30)
        except TimeoutError as exc:
            raise HTTPException(408, "读取图片超时，请重试。") from exc
        except ClientDisconnect as exc:
            raise HTTPException(400, "图片传输中断。") from exc
        yield body


async def compute(function, *args, **kwargs):
    async with _compute:
        try:
            return await run_in_threadpool(function, *args, **kwargs)
        except MemoryError as exc:
            raise HTTPException(503, "可用内存不足，请关闭占用内存的程序或缩小图片后重试。") from exc


async def image_body(request: Request):
    length = request.headers.get("content-length")
    if length and length.isdecimal() and int(length) > MAX_BYTES:
        raise HTTPException(413, "图片不能超过 20 MiB。")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "图片不能超过 20 MiB。")
        body.extend(chunk)
    return body


@app.middleware("http")
async def privacy_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path in {"/api/detect", "/api/redact", "/"}:
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.delete("/api/detect", status_code=204)
def discard_detection(x_detection: str = Header()):
    vision.discard(x_detection)
    return Response(status_code=204)


@app.post("/api/detect")
async def detect(request: Request, example: str | None = None,
                 scope: Literal["all", "visual", "text"] = "all"):
    if example is not None and scope != "all":
        raise HTTPException(422, "预设结果不支持切换检测范围。")
    async with image_job(request) as body:
        token, image, regions, status, text_strength = await compute(
            vision.detect, body, example, scope=scope, with_status=True, with_strength=True)
    return {"image": image, "detections": display_regions(regions),
            "source": "replay" if example else "live", "token": token,
            "downscaled": example is None and scope != "visual" and max(image.values()) > vision.MAX_DETECT_EDGE,
            "text_detection": status, **({"text_strength": text_strength} if text_strength else {})}


@app.post("/api/redact")
async def redact(request: Request, x_detection: str | None = Header(None),
                 x_manual: str | None = Header(None),
                 selected: list[str] = Query(min_length=1),
                 method: Literal["solid", "mosaic", "blur"] = "solid",
                 strength: int = Query(60, ge=1, le=100),
                 text_level: str | None = Query(None, max_length=32)):
    async with image_job(request) as body:
        png = await compute(vision.render, body, x_detection, selected, method, strength, x_manual, text_level)
    return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})
