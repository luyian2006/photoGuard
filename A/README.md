# PhotoGuard A 交付材料

## 小人脸与困难二维码优化（2026-12-28，当前行为）

针对 384×384 场景补充有界人脸尺度确认；二维码增加反色/透视整码结构候选、时序线复核和碎片归并，并取消 0.5 分直接放行。模型与公开接口保持兼容，已启动服务需重启。当前策略为 `geometry-union-v4` / `qr-text-evidence-v2`。30 张问题图的前后结果、旧回归检查和剩余漏检见 [优化与复测报告](docs/CHALLENGE_REPAIR_20261228.md)。这些结果不能替代千图全量复测。

## 二维码文字误检优化（2026-12-27，历史行为）

当前二维码流程增加分数与定位图案审核，过滤低分文字候选，同时保留遮挡及小码救援。模型权重未替换，原接口继续使用；已启动服务需重启。实现、复测口径与限制见 [文字误检优化说明](docs/QR_TEXT_FALSE_POSITIVE_FIX_20261227.md)。

## C 反馈修复（2026-12-25，基础行为）

本轮保留三份模型权重、函数签名和 Region 主字段，修改推理与后处理：二维码增加有界局部窗口、CLAHE 增强、整图四方向补检和独立结构定位补检；对遮挡形成的矩形碎片补偿可能缺失的边。人脸改为完整框优先的固定锚合并，并按模型来源和小框多方向证据过滤误检，暗光弱候选另做 gamma 确认。模型输入先缩小再旋转，坐标始终映射回原尺寸。

当时策略为 `geometry-union-v3`。下面的冻结阈值、旧输出数量和旧指标属于历史记录，不能作为本轮指标。复测范围、实测结果和边界见 [C 反馈修复说明](docs/C_FEEDBACK_FIX_20261225.md)。C 继续使用原来的 `detect_faces`、`detect_qr_codes`、`assign_ids` 和脱敏接口即可，无需改请求参数。

## 旋转检测与低负载运行

人脸默认依次检测 0/90/180/270°，将框映射回 EXIF 校正后的原图后合并；二维码采用完整框优先的包含式合并，必要时使用 OpenCV 定位结构辅助区分碎片和独立二维码，不解码内容。无需训练或新增模型。接口和限制见 [旋转修复说明](docs/ROTATION_SUPPORT.md)。

推荐通过 `python -m tools.low_cpu --module demo --input examples/exif.jpg --output outputs/rotation_manual --all` 运行。该启动器只限制当前进程：单个逻辑 CPU、最低优先级和单线程数值库。少量真实推理验证命令是 `python -m tools.rotation_smoke`（默认仅正向、90° 两张合成样例，自动采用同样限制）。不要同时运行多个验证进程。

## 重复框修复（2026-12-18）

2026-12-18 重复框修复：`detect_faces` / `detect_qr_codes` 在编号前增加几何合并，同一目标的重复候选只输出一个外包框；相应计数、JSON 和脱敏 Mask 同步更新。原始模型权重及 `detect_rows` 历史输出保持不变。当前对外输出已包含新后处理，旧冻结报告的精度指标与候选数量不能直接作为新版本指标。规则和复测结果见 [重复框修复说明](docs/DEDUPLICATION.md)。

最终GitHub交付准备状态见 [提交状态与许可阻塞](docs/GITHUB_DELIVERY_STATUS.md)。本目录是可独立导入的 A 模块，冻结需求来自 main `55d2ed8fc4fff630baa4ed00ddb3240127d587ed`。验收见 [最终报告](docs/A_FINAL_DELIVERY_ACCEPTANCE.md)。未提交远程，未获得 C 正式联调确认。

正式检测：YuNet B_F4 原图阈值 .50 + SCRFD-10G BN KPS 1280 阈值 .30，保持 F7 逐模型排序和坐标完全相同框去重。二维码 YOLOv8n V2 阈值 .025，先 .001 推理/NMS 后筛选，CPU FP32。只检测位置，不进行身份识别或二维码内容解码。旧 OpenCV 方法仅作为历史基线记入实验报告。

## Windows PowerShell 安装与启动

先安装 Python 3.13（本机实测 3.13.2）。进入本交付 A 目录，执行以下完整命令。CPU 不要求 CUDA；依赖联网下载，不会自动下载模型。

```powershell
py -3.13 -m venv .venv
$py = Join-Path $PWD '.venv/Scripts/python.exe'
& $py -m pip install --index-url https://pypi.org/simple -r requirements.lock.txt
if ($LASTEXITCODE -ne 0) { throw '依赖安装失败' }
& $py -m pip check
# 从受控交付获取三份权重后填写位置，也可放入 models/ 对应文件名。
$env:PHOTOGUARD_YUNET_MODEL = Join-Path $PWD 'models/F4_dynamic.onnx'
$env:PHOTOGUARD_SCRFD_MODEL = Join-Path $PWD 'models/scrfd_10g.onnx'
$env:PHOTOGUARD_QR_MODEL = Join-Path $PWD 'models/qr_v2.pt'
$env:PYTHONPATH = "$PWD"
& $py -m tools.check_models
& $py -m unittest discover -s tests -v
& $py -m examples.minimal
& $py demo.py --input examples/mixed.png --output outputs/demo --all --method solid
& $py demo.py --input examples/mixed.png --output outputs/none --select none
& $py -m tools.acceptance
```

`requirements.txt` 固定直接依赖；`requirements.lock.txt` 固定实测的完整依赖。本次在独立 `.venv` 通过 PyPI 实装，`include-system-site-packages=false`，没有借用历史训练包。安装与实测版本见 `docs/evidence/environment.json`、`pip_check.log`。Python 本身仍需系统安装，并非随包便携解释器。

模型获取与校验详见 [models/README.md](models/README.md)。三份冻结权重已按用户明确确认的授权纳入 `A/models/`，默认相对路径可直接加载；原本地交付暂存根的 `private_models/` 仅用于该机演示，不随仓库交付，禁止提交。换机器需由模型保管人提供确切字节的 F4 和 QR V2，无法取得时明确阻塞，不以原 2023mar 权重或 OpenCV 替代。

## 使用与预期输出

`from algorithms.face_detector import detect_faces` 等原导入路径保持不变；[API.md](API.md) 列出签名和部署差异。最小 Python 例子在 `examples/minimal.py`，不依赖 CLI。`detect_faces(image,model_path)` 第二参数仍必需，传最终 B_F4 权重路径。

CLI 输出 `preview.png`、`detections.json`、`mask.png`、`redacted.png`、`run.json`。合成 mixed 的实测为 1 个人脸候选、3 个二维码候选；存在误报，候选数不是 GT。多目标样例实测为 2 人脸/5 二维码候选。`examples/expected/` 是实际运行的 JSON、选择、Mask 和各方式 PNG。固定图像、依赖和权重时可作回归参照，时长随硬件变化。

`preview.png` 包含未脱敏原图内容，仅供本地审核；最终分享应仅使用经过人工核查的 `redacted.png`。检测与脱敏不保证已保护所有隐私区域。

`python -m tools.acceptance` 每次自动创建独立的 `outputs/acceptance/<UTC时间戳_随机编号>/`，其中 `cases/` 保存本次JSON、选择、Mask及PNG，`evidence/` 保存测试和环境记录，`environment.freeze.txt` 记录本次依赖。`python -m tools.check_models` 每次创建 `outputs/check_models/<UTC时间戳_随机编号>/model_inventory.json`。两个工具均打印本次目录，不覆盖冻结的 `examples/expected/`、`docs/evidence/` 或 `requirements.lock.txt`。新运行目录只供本地检查，不纳入公开ZIP。

可用 `--select F001` 部分选择；重叠基础区域若只选一方会报错，需同时选择冲突区域或全部取消。`--select none` 输出原像素不变；`--expand 0..100` 保留原默认4像素椭圆膨胀，裁至图像边界并保护未选中区域。solid/mosaic/blur 均保留。输出目录中同名产物会被覆盖，应为每次运行分配不同目录；输入路径与输出文件冲突会被拒绝。

## 运行边界

正式交付只支持并验收 CPU。历史实验使用 CUDA PyTorch 训练不代表当前 F7 生产支持 GPU；未提供或标记 GPU 推理 PASS。未来 GPU 改动需另验预处理和数值一致性。

SCRFD 动态 1280 输入会产生静态输出形状声明警告；历史同样存在，解码按实际形状及 stride 验证，不修改 ONNX 或静默换尺寸。CPU 首次加载有额外成本。

Recall-first 不承诺保护全部隐私。人脸 dev Recall 86.34% 仍有1468 FN，未扩张 GT 完整覆盖14.22%；QR 小验证集49个GT全检出并非零漏检保证。合成 `qr_fullframe_failure.png` 已知漏检；EXIF旋转合成图也可能漏脸。人工核查、补选需求应由团队后续设计。

公开范围为本目录明确文件及四份待提交 A.md，详见 `docs/PUBLIC_FILES.txt`。团队代码许可、SCRFD 研究限制及 YOLO AGPL 整体发布条件须由团队确认，详见模型许可说明。本次没有发布、提交、推送、PR 或修改 B/C。

`docs/PUBLIC_SHA256.json` 按未来仓库相对路径列出公开文件及四份待提交 `docs/deliverables/week-1..4/A.md` 的SHA256；哈希清单自身 `A/docs/PUBLIC_SHA256.json` 明确不参与自哈希。四份文档在本检出的 `docs/deliverables/week-1..4/A.md`，纳入同一次本地提交；公开推送仍待许可确认。
