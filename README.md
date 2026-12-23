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

## 在 C 中使用真实文字检测

按 [B 模型及环境安装](B/docs/C_REAL_OCR_QUICKSTART.md) 准备 Python 3.11 和模型。在上文启动 Uvicorn 前，在同一 PowerShell 窗口设置 B 解释器的绝对路径。C 使用自己的 Python 环境。

```powershell
$env:PHOTOGUARD_B_PYTHON = 'D:\envs\photoguard_b\python.exe'  # 改为实际路径
```

打开 B/examples/email.png，点击“检测敏感文字”，勾选候选并生成脱敏结果，下载原尺寸 PNG。真实照片模式只检测文字。访客证演示保留模拟人脸和二维码。参见 [集成契约](B/INTEGRATION.md)。

## B 联调交付

C 可先使用 [B 接口交付入口](B/API.md) 与 [无模型联调素材](B/contracts/README.md)，无需等待人工标注或安装 OCR 依赖。

见 [B 运行说明](B/README.md)、[B→C 衔接](B/docs/C_HANDOFF.md)及 [Python 兼容性评估](B/docs/PYTHON_COMPATIBILITY.md)。B 已验证的解释器为 Python 3.11，C 通过独立进程调用 B，无需把 Paddle 安装到 C 环境。
