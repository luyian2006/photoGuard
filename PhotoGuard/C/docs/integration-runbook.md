# PhotoGuard 本机部署与验收

[项目安装与启动](../../README.md) · [用户说明](user-guide.md)

## 1. 运行目录

以下步骤从包含 run.py、requirements.txt、A、B 和 C 的 PhotoGuard 目录执行。Windows x64 的网页和视觉环境使用 Python 3.13，文字工作进程使用 Python 3.12 或 3.11。网页直接提供静态文件，无需 Node.js。

## 2. 安装项目

执行 `py -3.13 run.py --setup`。安装器在 C/.venv 与 C/outputs/b-env 分别安装同一份 [依赖清单](../../requirements.txt) 中符合解释器版本的依赖，并运行 pip check。可用 --ocr-python 指定创建文字环境所用的基础解释器。已有环境会复用，若版本不符请先备份后移开旧环境。

手工排查时可分别执行以下命令。

```powershell
C/.venv/Scripts/python.exe -m pip check
C/outputs/b-env/Scripts/python.exe -m pip check
C/.venv/Scripts/python.exe -c "from A.algorithms.model_config import model_path; print([model_path(k).name for k in ('yunet','scrfd','qr')])"
```

## 3. 模型准备

[视觉模型](../../A/models/README.md) 包括 F4_dynamic.onnx、scrfd_10g.onnx 和 qr_v2.pt。文字分支使用仓库内的 PP-OCRv5 和 009 分类器。首次安装还需获取 [D049 多语言 NER](../../B/pretrained/README.md)。若联网不便，在安装命令后加 --ner-dir 和本地模型目录。单独复查模型可运行 `C/outputs/b-env/Scripts/python.exe B/tools/prepare_models.py`。

## 4. 启动、停止和更新

运行 `python run.py` 或双击 Start_PhotoGuard.cmd。启动脚本使用 C/.venv，并自动选择 C/outputs/b-env 的文字解释器。自定义文字环境可在启动前设置 PHOTOGUARD_B_PYTHON。服务只监听 127.0.0.1，默认端口 8000，按 Ctrl+C 停止。更新依赖后重新执行安装命令。

可选并行模式会预热模型，适合内存充足的机器。预热完成后，不超过 1600 万像素的图片可并行处理，较大图片保持串行。

```powershell
$env:PHOTOGUARD_FAST_LOCAL = "1"
$env:PHOTOGUARD_CPU_THREADS = "2"
$env:PHOTOGUARD_FACE_THREADS = "4"
$env:OMP_NUM_THREADS = "2"
$env:OPENBLAS_NUM_THREADS = "1"
python run.py
```

**MKL-DNN 文字识别加速**在 Windows x64 上配置 B 独立环境后默认开启（设置了 PHOTOGUARD_B_PYTHON 或存在 C/outputs/b-env/Scripts/python.exe）。其他环境默认关闭。启动前可将 PHOTOGUARD_OCR_MKLDNN 设为 1 强制开启，设为 0 关闭，删除该变量恢复自动选择。此开关与并行检测相互独立。

仅主文字识别器使用 MKL-DNN，文字定位和局部复核保持原配置。不要给整个 OCR 管线开启 MKL-DNN。预热或首次文字检测后，访问 `http://127.0.0.1:8000/health` 查看 `ocr_backend`。未开启时没有此字段，`pending` 表示尚未完成第一次调用，`mkldnn` 表示加速配置调用成功，`fallback` 表示已切回普通模式。该字段表示配置状态，不代表硬件测速结果。

加速子进程报错、退出或等待超过 90 秒后，服务会关闭它，用普通配置对同一张图重试一次。两次共用 180 秒等待预算。若重试失败，请查看网页的文字检测提示，手动复核。回退后，重启服务才会再尝试加速。要主动关闭加速，在重启前设置 `$env:PHOTOGUARD_OCR_MKLDNN = "0"`。

## 5. 分层验收

另开终端二，回到同一 PhotoGuard 目录。若服务改用 8010，修改第一行即可。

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
