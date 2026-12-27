# PhotoGuard 本机部署与验收手册

[快速预览](../README.md) · [用户使用说明](user-guide.md) · [第三周验收记录](acceptance/2026-12-25.md)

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

这里使用 `A/requirements.txt`。A 独立环境的 `requirements.lock.txt` 与 C 的清单对 `idna` 锁定了不同版本，请勿把两份锁文件直接合装。仅运行 A 检测时可跳到第 4 节，文字模型缺失时需人工复核文字。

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

### 安装 D045 及校验模型

从主分支 `fa9262c` 起，`B/pretrained/` 已包含 PP-OCRv5 检测、识别权重和 009 分类器。D045 还需要多语言 NER。升级旧环境时也要重跑上面的 B 依赖安装。首次准备会下载约 181 MB 的公开文件，已有文件通过摘要检查会直接复用。离线安装可将下方 `--download` 改为 `--ner-dir 本地模型目录`，详见 [B 模型说明](../../B/pretrained/README.md)。

```powershell
C/outputs/b-env/Scripts/python.exe B/tools/prepare_models.py --download
if ($LASTEXITCODE -ne 0) { throw "B 模型校验失败" }
```

预期输出 `All model hashes verified.`。若失败，核对仓库版本、完整检出范围与文件校验值。旧路径 `B/models/paddlex/official_models/` 和旧清单的 .gitattributes 问题不再适用于这版。请勿跳过验证或自行替换权重。

默认模式 7（D045）会根据上下文判断敏感内容，局部复识通过时可缩窄遮挡框。导出按页面显示的框处理。若沿用旧配置，检查 `PHOTOGUARD_B_CONTEXT` 和 `PHOTOGUARD_B_LINEAR_MODEL` 是否覆盖了默认值。模式 `v2` 会退回旧规则。变更后重启服务，详见 [B 接入说明](../../B/INTEGRATION.md)。

## 4. 启动、停止和更新

在终端一运行以下命令。默认使用第 3 节的 B 环境。已有其他兼容环境时，将第一行改为指向其 python.exe 的绝对路径。只运行 A 和 C 可省略第一行。

```powershell
$env:PHOTOGUARD_B_PYTHON = (Resolve-Path C/outputs/b-env/Scripts/python.exe).Path
C/.venv/Scripts/python.exe -m uvicorn C.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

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
2. 完整环境下运行下面的回归与端到端测试。内存有限时先停服务跑回归，再启动服务跑第二条。
3. 用获准的测试图打开一次「本机检测」，补一个手动框，检查换图后旧下载已失效。大图还要核对方向、图片尺寸和小目标。

```powershell
C/.venv/Scripts/python.exe -m unittest discover -s C/tests -v
C/.venv/Scripts/python.exe C/tests/e2e_local.py
```

第一条应以 `OK` 结束，注意有无跳过项。第二条要求服务运行，使用 `B/examples/email.png` 验证真实检测、敏感文字框、1400 × 900 PNG 和框外像素，成功时输出 `PASS`。交付记录建议写明提交号、解释器版本、模型校验结果和失败步骤，避免保存识别原文。

## 6. 常见故障

| 现象 | 检查与处理 |
| --- | --- |
| 浏览器拒绝连接 | 看启动终端是否还在运行，核对网址端口。若提示地址占用，改用 `--port 8010` 并同步修改浏览器和验收地址 |
| 找不到 C、A 或模型清单 | 切回仓库根目录，确认不是仅检出 C 的稀疏工作区，使用正确的虚拟环境 |
| 默认示例正常，真实检测返回 503 | 先执行第 2 节的依赖和权重检查。若只在大图失败，检查可用内存，关闭其他推理任务并用较小副本复测 |
| 没有文字框 | 查看下方 OCR 状态表。确认终端一的 B 解释器、权重和模型路径，重启后用邮件样例验证 |
| 400 或 413 | 检查图片能否正常解码，是否超出格式、像素或文件大小限制 |
| 409 | 检查选区重叠、照片是否变更或检测记录是否过期。重新检测前记下手动框的位置 |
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

以下为接入新版 A 和 B 之前的历史数据。两张原文件（1952 × 3264、3648 × 2736）按第一张、第二张、第一张的顺序复测，三种方式共 9 次 PNG 解码、尺寸、EXIF 检查通过。测试脚本及子进程每 100 ms 采样的私有内存合计峰值约从 3794 MiB 降至 2517 MiB。旧版第二张 OCR 失败，旧版导出验证脚本也有调用顺序错误，故只比较检测阶段。第一张普通文字在缩小后未检出。另用 3420 × 2280 混合图在真实 HTTP 服务中检测到人脸、二维码、邮箱和手机框，仅选文字导出后逐像素比对通过。此测试不保证所有设备和超大图均可处理。

## 9. 主分支 fa9262c 接入复测

C 直接使用仓库内的 A、B 源码，不再回退到旧的本机快照。B 的模型清单已全量校验通过。C 回归 14 项、A 的 C 反馈专项 17 项、B 的运行模式和句内检测专项各 3 项均通过。邮件端到端测试通过。

| 实时样本 | 检查结果 |
| --- | --- |
| 3420 × 2280 混合图 | 1 个人脸框、1 个二维码框、2 个文字框。仅选文字导出后，原图坐标和框外像素核对通过 |
| S17 手持卡片 | 此前漏检的二维码现在返回 1 框 |
| M03O 遮挡二维码与邮箱 | 检出二维码和文字。纯色结果完整覆盖预标二维码区域 |
| S04 双人合照 | 同一人脸重复框消失，新增误检二维码 Q001，坐标为 [185, 519, 255, 577] |
| R05 手机扫描名片原图 | 3648 × 2736 原文件完成检测和 PNG 导出。检出屏幕二维码，仍有 1 个手部人脸误检。此前用缩小版测试，不能直接比较精度 |

本轮为定向复测，不代表全量准确率。分享前仍需逐项核对误检、漏检和边缘覆盖。
