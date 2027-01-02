"""Local runtime configuration shared by manual training and evaluation."""

from importlib import metadata
import os
from pathlib import Path
import platform
import shutil
import sys

from prepare import HERE, require


ULTRALYTICS_VERSION = "8.3.228"
CUDA_TORCH_VERSION = "2.11.0+cu128"
CUDA_TORCHVISION_VERSION = "0.26.0+cu128"
SUPPLEMENT = HERE / ".runtime/site-packages"

# The QR-only packages are appended after the existing CUDA environment.
if SUPPLEMENT.is_dir():
    try:
        if metadata.version("torch") == CUDA_TORCH_VERSION:
            sys.path.append(str(SUPPLEMENT))
    except metadata.PackageNotFoundError:
        pass


def environment():
    packages = {}
    for name in ("ultralytics", "torch", "torchvision", "numpy", "Pillow", "opencv-python", "matplotlib",
                 "ultralytics-thop", "polars", "polars-runtime-32", "psutil"):
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = None
    return {"python": platform.python_version(), "executable": sys.executable,
            "platform": platform.platform(), "packages": packages}


def require_weights(value):
    path = Path(value).expanduser().resolve()
    require(path.is_file() and path.suffix.lower() == ".pt" and path.stat().st_size > 0,
            f"A non-empty local .pt file is required: {path}")
    return path


def verify_coco_yolov8n(model):
    layers = model.model.yaml["backbone"]
    parameters = sum(p.numel() for p in model.model.parameters())
    require(model.task == "detect" and len(model.names) == 80 and model.names[0] == "person"
            and any(layer[2] == "C2f" for layer in layers)
            and 2_800_000 <= parameters <= 3_500_000, "Expected the pretrained COCO YOLOv8n architecture")
    return parameters


def enable_local_runtime():
    config = HERE / ".runtime"
    (config / "Ultralytics").mkdir(parents=True, exist_ok=True)
    os.environ.update(YOLO_CONFIG_DIR=str(config), YOLO_OFFLINE="true", YOLO_AUTOINSTALL="false",
                      MPLCONFIGDIR=str(config / "matplotlib"), MPLBACKEND="Agg")
    font = config / "Ultralytics/Arial.ttf"
    if not font.is_file():
        import matplotlib
        from matplotlib import font_manager

        arial = next((Path(f) for f in font_manager.findSystemFonts() if Path(f).name.lower() == "arial.ttf"), None)
        font_source = arial or Path(matplotlib.get_data_path()) / "fonts/ttf/DejaVuSans.ttf"
        temporary = font.with_suffix(f".{os.getpid()}.tmp")
        shutil.copyfile(font_source, temporary)
        temporary.replace(font)
    from ultralytics import settings

    settings.update({key: False for key in (
        "sync", "wandb", "comet", "clearml", "mlflow", "raytune", "tensorboard", "dvc", "neptune", "hub"
    ) if key in settings})


def require_runtime():
    versions = environment()["packages"]
    require(versions["ultralytics"] == ULTRALYTICS_VERSION and all(
        versions[k] for k in ("torch", "torchvision", "opencv-python", "matplotlib")
    ), f"Install the documented local environment first. Detected: {versions}")
    enable_local_runtime()
