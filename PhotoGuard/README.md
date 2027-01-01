# PhotoGuard 项目代码

PhotoGuard 是 2026 年《计算机视觉与多媒体信息处理》课程的工程实践项目。系统面向照片发布前的隐私检查。例如，用户上传快递面单时，系统会查找二维码、收件人姓名、电话和地址。用户可以保留商品信息，取消误选区域，手动补上漏检区域，再生成与原图尺寸一致的 PNG。

网页与检测服务在本机运行。用户可选择全部检测、视觉检测或文字检测。四档文字强度控制哪些候选参与复核，默认第 3 档。纯色遮挡、马赛克与高斯模糊控制选中区域的处理效果。分享前请检查实际导出文件。

| 模块 | 工作内容 |
| --- | --- |
| [A · 视觉检测与脱敏](A/README.md) | 融合 YuNet 和 SCRFD 的人脸候选，结合目标检测与几何结构定位二维码，按选区生成遮罩 |
| [B · 敏感文字](B/README.md) | 运行 PP-OCRv5，结合字段格式、版面位置和多语言人名识别筛选候选 |
| [C · 网页与集成](C/README.md) | FastAPI 调度检测任务，统一图像坐标和交互选区，生成可下载的图片 |

## 快速启动

以下命令在本文件所在的 PhotoGuard 目录执行。Windows x64 请准备 64 位 Python 3.13 和 Python 3.12（文字环境也支持 3.11），建议安装 Python Launcher。网页使用原生 HTML、CSS 和 JavaScript，无需 Node.js 或前端构建工具。

首次安装运行一条命令，自动创建两个虚拟环境、安装依赖、执行 pip check 并校验模型。首次联网会下载 Python 依赖和约 181 MB 的多语言 NER 文件。

```powershell
py -3.13 run.py --setup
```

安装后双击 **Start_PhotoGuard.cmd**，或在终端执行以下命令。服务启动成功后自动打开 [本机工作台](http://127.0.0.1:8000/)。按 Ctrl+C 停止。

```powershell
py -3.13 run.py
```

- 如果使用 Conda 或没有 py 启动器，在 Python 3.13 环境中执行 `python run.py --setup --ocr-python "D:\envs\ocr\python.exe"`，将示例路径换成实际的 Python 3.12 或 3.11 解释器。
- 有本地 NER 权重时，在安装命令后加 `--ner-dir "D:\models\ner035"`。文件名及校验方式见 [模型说明](B/pretrained/README.md)。
- 端口冲突或无需自动打开浏览器时，可执行 `python run.py --port 8010 --no-browser`。
- macOS / Linux 可用 python3.13 run.py --setup 和 python3.13 run.py，需同时提供 python3.12 或 python3.11。完整检测流程以 Windows x64 为验证平台。

## 依赖与配置

[requirements.txt](requirements.txt) 是三个模块共用的 Python 依赖清单。安装脚本按 Python 版本在两个环境中分别读取该文件。单独在当前解释器执行一次 pip install 只会安装对应的一组。

| 进程 | Python 与环境 | 主要依赖 |
| --- | --- | --- |
| A + C | 3.13，C/.venv | NumPy 2.4.0、opencv-python 4.14、ONNX Runtime 1.25.1、PyTorch、FastAPI |
| B | 3.12 或 3.11，C/outputs/b-env | NumPy 2.3.5、opencv-contrib-python 4.10、ONNX Runtime 1.22.1、PaddleOCR |

PaddleX 3.8.0 要求 NumPy 低于 2.4，两种 OpenCV 发行包还会写入同一个 cv2 模块。独立的文字子进程让两套依赖各自加载。日常启动自动查找文字解释器，无需手动激活两个环境。

更多说明见 [部署与验收](C/docs/integration-runbook.md)、[网页操作](C/docs/user-guide.md)、[实验数据与复核](../Experiments/B_OCR与敏感文字识别/README.md)。
