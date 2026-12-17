# PhotoGuard

PhotoGuard 是面向日常照片分享的计算机视觉课程项目，目标是定位照片中的人脸、二维码和敏感文字，由用户确认区域后进行脱敏和导出。

| 目录 | 职责 |
| --- | --- |
| `A/` | 人脸、二维码定位与图像处理。 |
| `B/` | OCR 与敏感文字规则。 |
| `C/` | Web 交互与系统集成。 |
| `docs/deliverables/` | 第 1 至第 4 周的团队交付清单。 |

[C 数据契约](C/docs/data-contract.md) · [团队交付清单](docs/deliverables/README.md)

## 本地运行 C

在仓库根目录使用 PowerShell，运行环境为 Python 3.13。

```powershell
Set-Location C
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

[首页](http://127.0.0.1:8000/) · [健康检查](http://127.0.0.1:8000/health) · [模拟检测接口](http://127.0.0.1:8000/api/mock/detections)

## B 联调交付

C 可先使用 [B 接口交付入口](B/API.md) 与 [无模型联调素材](B/contracts/README.md)，无需等待人工标注或安装 OCR 依赖。

见 [B 运行说明](B/README.md)、[B→C 衔接](B/docs/C_HANDOFF.md)及 [Python 兼容性评估](B/docs/PYTHON_COMPATIBILITY.md)。B 已验证的解释器为 Python 3.11，C 的 3.13 环境尚未完成共同依赖和真实 OCR 验收。
