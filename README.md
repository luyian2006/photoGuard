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

在 VS Code 打开仓库根目录并按上方命令创建 `C/.venv` 后，可从「终端 → 运行任务」选择「PhotoGuard: 在终端启动 C」。用集成终端的 Ctrl+C 或「终止任务」停止服务。

### 本地 A/B 联调

C 的基础运行环境只包含 Web 服务与图像依赖。实时联调还需要 A/B 各自依赖与已核验模型。B 依赖使用独立 Python 环境，避免与 A/C 冲突。环境变量 `PHOTOGUARD_B_PYTHON` 指定该环境的解释器路径。详细步骤、隔离方式和验收命令见 [C 联调与部署说明](C/docs/integration-runbook.md)。B 默认使用 D045。升级时请在 B 环境重新安装 `B/requirements-b-lock.txt`，执行 `python B/tools/prepare_models.py --download` 补齐多语言 NER 权重，离线可用 `--ner-dir`。详见 [模型说明](B/pretrained/README.md)。本地环境、缓存和额外模型副本放在 `C/outputs/`，该目录不纳入 Git。
