"""Install or run the local PhotoGuard workbench. Only the standard library is needed for setup."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import webbrowser

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "C/.venv"
OCR = ROOT / "C/outputs/b-env"


def interpreter(folder):
    return folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def find_python(versions, override=None):
    candidates = [[override]] if override else [[sys.executable]]
    if not override:
        for version in versions:
            if os.name == "nt" and shutil.which("py"):
                candidates.append(["py", "-" + version])
            candidates.append(["python" + version])
    for command in candidates:
        try:
            result = subprocess.run(
                [*command, "-c", "import sys; print('%s.%s' % sys.version_info[:2])"],
                capture_output=True, text=True, timeout=15,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.returncode == 0 and result.stdout.strip() in versions:
            return command
    raise SystemExit("需要 Python " + " 或 ".join(versions) + "，请检查解释器路径。")


def install(folder, versions, override=None):
    exe = interpreter(folder)
    if not exe.is_file():
        base = find_python(versions, override)
        subprocess.run([*base, "-m", "venv", folder], check=True)
    find_python(versions, str(exe))
    for args in (["install", "-r", "requirements.txt"], ["check"]):
        subprocess.run([exe, "-m", "pip", *args], cwd=ROOT, check=True)


def setup(args):
    install(OCR, ("3.12", "3.11"), args.ocr_python)
    install(WEB, ("3.13",))
    source = ["--ner-dir", str(args.ner_dir.resolve())] if args.ner_dir else ["--download"]
    subprocess.run([interpreter(OCR), "B/tools/prepare_models.py", *source], cwd=ROOT, check=True)
    subprocess.run([interpreter(WEB), "-c",
                    "from A.algorithms.model_config import model_path; "
                    "print([model_path(k).name for k in ('yunet','scrfd','qr')])"],
                   cwd=ROOT, check=True)
    print("环境和模型已就绪。运行 python run.py 启动工作台。")


def main():
    parser = argparse.ArgumentParser(description="启动 PhotoGuard 本机工作台")
    parser.add_argument("--setup", action="store_true", help="安装两个环境并校验模型")
    parser.add_argument("--ocr-python", help="创建 OCR 环境的 Python 3.12 或 3.11 路径")
    parser.add_argument("--ner-dir", type=Path, help="本地 NER 模型目录，省略时安装阶段下载")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    args = parser.parse_args()
    if args.setup:
        return setup(args)
    if args.ocr_python or args.ner_dir:
        parser.error("--ocr-python 和 --ner-dir 仅用于 --setup")
    if not 1 <= args.port <= 65535:
        parser.error("端口范围为 1 至 65535")
    web = interpreter(WEB)
    if web.is_file() and Path(sys.prefix) != WEB:
        return subprocess.call([web, "-B", Path(__file__), *sys.argv[1:]])
    if interpreter(OCR).is_file():
        os.environ.setdefault("PHOTOGUARD_B_PYTHON", str(interpreter(OCR)))
    if not os.environ.get("PHOTOGUARD_B_PYTHON"):
        print("未发现独立文字环境，完整检测请先运行 python run.py --setup。")
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
    os.chdir(ROOT)
    try:
        import uvicorn
        from C.main import app
    except ImportError as exc:
        raise SystemExit(f"依赖加载失败：{exc}。请先运行 python run.py --setup。") from exc

    class Workbench(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets=sockets)
            if self.started and not args.no_browser:
                webbrowser.open(f"http://127.0.0.1:{args.port}/")

    Workbench(uvicorn.Config(app, host="127.0.0.1", port=args.port, access_log=False)).run()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except KeyboardInterrupt:
        pass
