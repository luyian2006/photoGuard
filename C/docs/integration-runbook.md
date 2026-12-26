# C 本地联调与运行手册

## 目录约定

- `A/`、`B/` 是仓库交付源码，各模块保留独立依赖清单。
- `C/` 是网页、FastAPI、集成适配及 C 测试。
- `C/outputs/` 用于忽略的虚拟环境、模型、日志和本地测试图片，不提交 Git。
- 不要将个人照片、识别文字、实验权重或运行环境加入版本库。

## 启动网页与 A

从仓库根目录使用 PowerShell：

```powershell
C/.venv/Scripts/python.exe -m uvicorn C.main:app --host 127.0.0.1 --port 8000
```

C 的基础依赖安装和 A 模型设置分别参照 `C/requirements.txt` 与 A 的模型文档。启动后检查 `/health`、`/api/mock/detections`，再用工作台的打开样例操作验证 A。A 的运行依赖装在 C 环境中，具体版本以 A 自身要求为准。

## 启用 B OCR

B 使用独立 Python 环境。当前 B 锁文件已在 Python 3.12 环境验证安装。首次准备步骤：

```powershell
uv venv --python 3.12 C/outputs/b-env
$env:UV_CACHE_DIR = "$PWD/C/outputs/uv-cache"
uv pip install --python C/outputs/b-env/Scripts/python.exe -r B/requirements-b-lock.txt
```

B/pretrained 已包含 PP-OCRv5 检测、识别模型及 009 分类器。默认运行 017，无需设置额外模型路径。以下命令离线核验 SHA-256。

```powershell
C/outputs/b-env/Scripts/python.exe B/tools/prepare_models.py
```

如果脚本报告模型清单哈希不匹配，应停下并让 B 核对上游修订与清单。禁止关闭哈希检查或替换为未确认的权重。配置解释器并启动 C：

```powershell
$env:PHOTOGUARD_B_PYTHON = "$PWD/C/outputs/b-env/Scripts/python.exe"
C/.venv/Scripts/python.exe -m uvicorn C.main:app --host 127.0.0.1 --port 8000
```

C 在本地将已解码、方向校正后的图像像素通过长度帧传给 B 子进程。图像不写入临时文件。OCR 模型只加载一次并由子进程复用。可设置 `PHOTOGUARD_B_PYTHON` 指向任意兼容的隔离环境；未设置时，C 尝试使用 `C/outputs/b-env`，再回退到 C 当前解释器。

## 验收

```powershell
C/.venv/Scripts/python.exe -m unittest discover -s C/tests -v
C/.venv/Scripts/python.exe C/tests/e2e_local.py
```

端到端脚本要求服务已在本机 8000 端口启动、B OCR 环境和模型已准备。它使用 B 仓库中的合成邮件图片，验证真实 OCR、候选脱敏、PNG 导出尺寸和遮挡外像素不变。脚本不把识别文字打印到终端。

页面状态说明：`ready` 表示存在敏感文字候选；`ordinary` 表示检测到文字但当前规则没有敏感命中；`no_text` 表示未检测到文字；`unavailable` 表示 B 代码、依赖或模型未就绪；`failed` 表示推理异常；`skipped` 表示该流程没有执行文字识别。无候选不能作为图片已经安全的证明，仍需人工检查。

## 边界

C 负责请求编排、数据展示、用户选择和结果导出。检测算法和模型配置由 A/B 各自维护。A/B 升级后重启 C 并运行回归测试。C 不修改冻结的数据接口。上述样例检查证明联调路径可用，不代表真实场景准确率。
