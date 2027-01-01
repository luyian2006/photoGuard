# PhotoGuard 本机部署与验收手册

[快速预览](../README.md) · [用户使用说明](user-guide.md)

适用于 Windows PowerShell 单机部署。全程在包含 `A`、`B`、`C` 的仓库根目录执行。只想看前端时，按快速预览安装 C 即可。以下步骤按需执行，已有可用环境时可直接进入第 4 节。

## 1. 确认运行模式和目录

| 需要的能力 | 环境 | 验证方式 |
| --- | --- | --- |
| 网页和默认访客证 | 完整源码、C 依赖 | 默认页出现 5 个预设区域 |
| 人脸、二维码 | 上述环境加 A 依赖和 3 份权重 | 打开「人脸与二维码」样例，复核候选 |
| 敏感文字 | 上述环境加独立 B 解释器和 OCR 模型 | 运行第 5 节邮件样例测试 |

本机验证环境为 Windows、CPU、A/C 使用 Python 3.13.9、B 使用 Python 3.12.3。下方命令按 3.13 和 3.12 两个版本编写。B 单独交付文档也记录了 3.11 环境。无需在 C 环境安装 PaddleOCR。

```powershell
Get-Location
Get-Item A/models/manifest.json, B/models-manifest.json, C/main.py
py -0p
```

如果缺文件，先检查工作目录和克隆范围。只复制 C 目录无法运行。若未安装 Windows Python 启动器，可用对应版本的 python.exe 绝对路径代替 `py -3.13` 或 `py -3.12`。

## 2. 安装 C 和 A

未创建 C 环境时先执行第一行。已按快速预览准备过环境，可从第二行开始。

```powershell
py -3.13 -m venv C/.venv
C/.venv/Scripts/python.exe -m pip install -r C/requirements.txt -r A/requirements.txt
C/.venv/Scripts/python.exe -m pip check
C/.venv/Scripts/python.exe -c "from A.algorithms.model_config import model_path; print([model_path(k).name for k in ('yunet','scrfd','qr')])"
```

确认 pip 未报告依赖损坏，模型校验输出 `F4_dynamic.onnx`、`scrfd_10g.onnx` 和 `qr_v2.pt`。当前仓库在 `A/models/` 提供这三个文件。校验失败时检查是否下载了完整权重，按 [A 模型说明](../../A/models/README.md) 恢复对应版本。

搭建联合环境使用 `A/requirements.txt` 和 `C/requirements.txt`。仅运行 A 检测时可跳到第 4 节，文字模型缺失时需人工复核文字。

## 3. 安装独立 OCR 环境

以下两种安装方式任选一种。不要把队友电脑上的虚拟环境整个复制过来。

### 使用 Python 启动器和 pip

```powershell
py -3.12 -m venv C/outputs/b-env
C/outputs/b-env/Scripts/python.exe -m pip install -r B/requirements-b-lock.txt
C/outputs/b-env/Scripts/python.exe -m pip check
```

### 已安装 uv 时

```powershell
uv venv --python 3.12 C/outputs/b-env
uv pip install --python C/outputs/b-env/Scripts/python.exe -r B/requirements-b-lock.txt
uv pip check --python C/outputs/b-env/Scripts/python.exe
```

### 安装 D049 及校验模型

`B/pretrained/` 已包含 PP-OCRv5 检测、识别权重和 009 分类器。D049 使用与 D045 相同的多语言 NER 模型和依赖。首次准备会下载约 181 MB 的公开文件，已有文件通过摘要检查会直接复用。离线安装可将下方 `--download` 改为 `--ner-dir 本地模型目录`。 [B 模型说明](../../B/pretrained/README.md)

```powershell
C/outputs/b-env/Scripts/python.exe B/tools/prepare_models.py --download
if ($LASTEXITCODE -ne 0) { throw "B 模型校验失败" }
```

预期输出 `All model hashes verified.`。若失败，核对仓库版本、完整检出范围与文件校验值。旧路径 `B/models/paddlex/official_models/` 和旧清单的 .gitattributes 问题不再适用于这版。请勿跳过验证或自行替换权重。

默认模式 7（D049）提供四档文字候选，工作台默认 3 档，局部复识通过时可缩窄遮挡框。导出按页面显示的框处理。若沿用旧配置，检查 `PHOTOGUARD_B_PROFILE`、`PHOTOGUARD_B_CONTEXT` 和 `PHOTOGUARD_B_LINEAR_MODEL` 是否覆盖了默认值。模式 `v2` 会退回旧规则。变更配置后重启服务。 [B 接入说明](../../B/INTEGRATION.md)

## 4. 启动、停止和更新

在终端一运行以下命令。默认使用第 3 节的 B 环境。已有其他兼容环境时，将第一行改为指向其 python.exe 的绝对路径。只运行 A 和 C 可省略第一行。

```powershell
$env:PHOTOGUARD_B_PYTHON = (Resolve-Path C/outputs/b-env/Scripts/python.exe).Path
C/.venv/Scripts/python.exe -m uvicorn C.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

**可选的本机加速模式**。完成 A、B 环境配置后，可用下面的命令替换上面的启动命令。服务启动时会预热模型，建议等网页的预热提示消失后再上传。对于不超过 1600 万像素的图片，预热后可并行检测人脸、二维码和文字。更大的图片仍按顺序处理，降低峰值内存占用。

```powershell
$env:PHOTOGUARD_B_PYTHON = (Resolve-Path C/outputs/b-env/Scripts/python.exe).Path
$env:PHOTOGUARD_FAST_LOCAL = "1"
$env:PHOTOGUARD_CPU_THREADS = "2"
$env:PHOTOGUARD_FACE_THREADS = "4"
$env:OMP_NUM_THREADS = "2"
$env:OPENBLAS_NUM_THREADS = "1"
C/.venv/Scripts/python.exe -m uvicorn C.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

并行检测会增加 CPU 和内存占用。如需恢复默认配置，停止服务后打开新的 PowerShell，执行本节第一组命令。

**MKL-DNN 文字识别加速**在 Windows x64 上配置 B 独立环境后默认开启（设置了 PHOTOGUARD_B_PYTHON 或存在 C/outputs/b-env/Scripts/python.exe）。其他环境默认关闭。启动前可将 PHOTOGUARD_OCR_MKLDNN 设为 1 强制开启，设为 0 关闭，删除该变量恢复自动选择。此开关与并行检测相互独立。

仅主文字识别器使用 MKL-DNN，文字定位和局部复核保持原配置。不要给整个 OCR 管线开启 MKL-DNN。预热或首次文字检测后，访问 `http://127.0.0.1:8000/health` 查看 `ocr_backend`。未开启时没有此字段，`pending` 表示尚未完成第一次调用，`mkldnn` 表示加速配置调用成功，`fallback` 表示已切回普通模式。该字段表示配置状态，不代表硬件测速结果。

加速子进程报错、退出或等待超过 90 秒后，服务会关闭它，用普通配置对同一张图重试一次。两次共用 180 秒等待预算。若重试失败，请查看网页的文字检测提示，手动复核。回退后，重启服务才会再尝试加速。要主动关闭加速，在重启前设置 `$env:PHOTOGUARD_OCR_MKLDNN = "0"`。

看到 Uvicorn 启动成功后，保持终端打开，访问 [本机网页](http://127.0.0.1:8000/)。只监听本机回环地址。避免将处理私人照片的开发服务直接开放给公网。

- 在启动终端按 `Ctrl+C` 正常停止。重启后旧的检测记录失效。
- 每次打开新 PowerShell 都需重新设置自定义解释器路径。未设置时，C 优先查找 Windows 默认 B 环境，再尝试当前解释器。
- 更新前停止服务，在仓库根目录检查 `git status -sb`。确认本地修改已妥善保存后，使用 `git pull --ff-only` 更新当前跟踪分支。依赖变动时重新安装，模型清单变动时重新校验，随后重启并复测。
- 若使用 macOS 或 Linux，将虚拟环境内的 `Scripts/python.exe` 换为 `bin/python`，使用 `export PHOTOGUARD_B_PYTHON="$PWD/C/outputs/b-env/bin/python"` 指定 OCR 环境。完整模型依赖在这些平台尚未验证。

## 5. 分层验收

另开终端二，回到同一仓库根目录。若服务改用 8010，修改第一行即可。

```powershell
$env:PHOTOGUARD_C_URL = 'http://127.0.0.1:8000'
Invoke-RestMethod "$env:PHOTOGUARD_C_URL/health"
(Invoke-RestMethod "$env:PHOTOGUARD_C_URL/api/mock/detections").detections.Count
```

健康接口应返回 `ok`，默认示例应有 5 个框。两项仅验证服务和示例数据。再按以下顺序验证真实能力。

1. 在网页中打开「人脸与二维码」样例，检查图框和列表同步，勾选一个区域，生成并打开下载的 PNG。
2. 在完整环境中，用本机获准的含邮箱或手机号的图片运行真实检测。选中文字区域导出纯黑 PNG，检查敏感值是否完整遮住、图片尺寸是否为原尺寸，以及框外文字是否保留。
3. 用获准的测试图打开一次「本机检测」，补一个手动框，检查换图后旧下载已失效。大图还要核对方向、图片尺寸和小目标。

验证记录可写明提交号、解释器版本、模型校验结果和失败步骤。图片与识别原文留在本机。

## 6. 常见故障

| 现象 | 检查与处理 |
| --- | --- |
| 浏览器拒绝连接 | 看启动终端是否还在运行，核对网址端口。若提示地址占用，改用 `--port 8010` 并同步修改浏览器和验收地址 |
| 找不到 C、A 或模型清单 | 切回仓库根目录，确认不是仅检出 C 的稀疏工作区，使用正确的虚拟环境 |
| 默认示例正常，真实检测返回 503 | 先执行第 2 节的依赖和权重检查。若只在大图失败，检查可用内存，关闭其他推理任务并用较小副本复测 |
| 没有文字框 | 查看下方 OCR 状态表。确认终端一的 B 解释器、权重和模型路径，重启后用邮件样例验证 |
| 400 或 413 | 检查图片能否正常解码，是否超出格式、像素或文件大小限制 |
| 409 | 检查照片是否变更或检测记录是否过期。重新检测前记下手动框的位置 |
| 422 | 清除无效选区，重新选择当前照片上的区域 |
| 429、超时或页面长时间等待 | 等上一个任务结束再重试。首次模型加载可能较慢，网页检测超时为 240 秒，OCR 子进程等待上限为 180 秒 |

## 7. 文字状态与数据管理

| `text_detection` | 含义 |
| --- | --- |
| `ready` | 有敏感文字候选，需核对是否应该遮挡 |
| `ordinary` | 识别到了文字，未命中当前规则 |
| `no_text` | 未识别到文字，仍可能漏检 |
| `unavailable` | B 代码、依赖或模型未就绪 |
| `failed` | 文字识别发生异常，可重试或手动补框 |
| `skipped` | 该流程没有执行文字识别 |

C 通过本机子进程向 B 传递校正方向后的像素。服务内存中暂存图片摘要和候选信息，可能含识别文字。检测记录有效期为 15 分钟，每个进程最多保留 64 条，达到容量时最早记录可能提前失效。请使用单个服务进程，避免多进程间找不到检测记录。

将本机日志和测试材料放在 Git 忽略的 `C/outputs/` 或仓库外的受控目录。请勿提交个人照片、识别原文、脱敏结果、虚拟环境或另行下载的模型。

## 8. 大图处理与复测

上传上限仍为 20 MiB 和 2400 万像素。实时检测时，A 接收方向校正后的原图，在内部限制人脸推理尺寸并分块检测二维码。B 的输入长边限制为 1440 像素，接口中的 downscaled 表示 OCR 输入是否缩小，image、bbox 和 corners 均使用方向校正后的原图坐标。导出重新读取原文件，手动框直接使用原图坐标。缩小可能漏掉小脸、小码和小字，请放大检查并补框。

每个服务进程同时执行一个检测或导出任务，可再接收一个等待中的请求。更多请求返回 429。内存紧张时请保持单进程运行。
