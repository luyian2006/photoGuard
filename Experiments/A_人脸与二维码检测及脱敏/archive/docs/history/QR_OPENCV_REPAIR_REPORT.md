> 历史实验报告归档：日期、阶段结论和命令仅反映当时状态，不作为本次工程验收。未打包的原始数据证据仅标记原位置；不得运行训练/全量评价命令。

# PhotoGuard OpenCV 二维码检测修复与验收

2026-12-14 · ZVZ-real-512 冻结验证集。

## 根因定位

在同一 OpenCV 4.14.0、同一 PNG 像素和原有 BGR 路径上重放旧调用。**313 次整图调用和 1,160 次局部调用的 `QRCodeDetector.detectMulti` 全部实际返回 `(False, None)`。** 七张重点样本的 33 次旧正式调用也全部如此。没有原生四角可进入 shape 解析、几何筛选、局部偏移、去重、裁剪或评价框收集。这次全零由**旧实现只使用原始像素上的单一原生检测策略，并且该策略在这批图上未交付候选**造成。这里没有进一步推断 OpenCV 内部是哪个特征检验造成失败。 旧全量原生返回（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/original_native_full.json`，未纳入公开包） · 七图旧调用追踪（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/original_trace/opencv_audit.json`，未纳入公开包）

正式入口从 `demo.py` 的原尺寸、EXIF 转正、uint8 BGR 读图开始，调用 `detect_qr_codes`，随后送入编号、预览和遮盖。验证读取相同尺寸的无损 PNG，先前审计已核实七张的 RGB 像素指纹。旧整图输入连续，局部 NumPy 切片可能不连续。整图同样失败，局部布局解释不了该次全零。旧局部标准窗覆盖全部 49 个真值外接框。实测 `detect` 和 `detectMulti` 均返回二元组，成功样本的角点为浮点四角，`detect` 观察到 `(1,4,2)`，`detectMulti` 观察到 `(N,4,2)`。原生探针保存了 flag、None、shape、dtype、每个四角及其门控结果。 经典原生探针（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/native_probe.json`，未纳入公开包） · ArUco 原生探针（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/aruco_probe.json`，未纳入公开包） · 像素审计（历史证据位置：`QR_OPENCV_DIAGNOSTIC.md`，未纳入公开包）

同一张 `Special_0022.tif` 上，经典单码 `detect` 及 OpenCV 自带的 ArUco QR 定位器给出了有效四角。对 `Special_0001.jpg`，放大和自适应二值化后的经典单码定位产生有效框。两种原生改进均不依赖解码或模型权重。

## 代码与试验方案

- `algorithms/qr_detector.py` 保留原分辨率的经典整图和 320 px 重叠局部 `detectMulti`。无有效整图框时尝试灰度放大和 ArUco 多码定位。还可用自适应二值化后的经典 `detect` 补位。ArUco 使用现有 OpenCV 包提供的实现，未引入依赖。放大检测的角点先除实际横纵比例，再加切片原图坐标。原生输入会转换为连续数组。
- 明确解析单四角和多四角的合法数组布局。保留有限值、面积、凸性、局部边界规则和 0.50 多边形去重阈值。无效或空的裁剪框被拒绝。公开接口保留 `category`、`corners`、`bbox`、`confidence`、`source`、`sources` 结构，仍由下游分配 `Q001` 等编号。新增可选原生追踪参数，不要求调用方传入。 `demo.py` 只更新 QR 检测器说明。
- 第一版在空局部窗用 2× 灰度多码定位补检。全量得到 22 TP、20 FP、27 FN，10 个小码均漏检。随后固定 192 px 窗和 25% 重叠做小码探针，选择含小码的验证图和两个非 QR 负样本。固定网格不使用真值位置。2× 没有新增小码，4× 找到两个不同的小码。第二版在长边 ≤640 px 且 ArUco 可用时，用 192 px／4× 的局部扫查替代第一版局部灰度备选，标准窗口仍做原始检测。 第一版结果（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_01/metrics.json`，未纳入公开包） · 小码探针（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/small_pyramid_probe.json`，未纳入公开包）

## 验收与完整指标

**验收 PASS，采用第二版作为正常工作的传统检测基线。** 冻结的 313 张图全部完成，包括 274 张负样本。正式接口产生了 29 个与人工框 IoU ≥0.50 的 TP。第二版比第一版多 7 个 TP，其中 2 个小码，FP 总数仍为 20。保留第二版作为当前实现。 第二版完整指标（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_02/metrics.json`，未纳入公开包）

| 方法 | TP | FP | FN | Precision | Recall | F1 | AP50 | 小码 Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 原 OpenCV | 0 | 0 | 49 | 0.00% | 0.00% | 0.00% | — | 0.00%（0/10） |
| 修复第一版 | 22 | 20 | 27 | 52.38% | 44.90% | 48.35% | — | 0.00%（0/10） |
| **正式修复第二版** | **29** | **20** | **20** | **59.18%** | **59.18%** | **59.18%** | — | **20.00%（2/10）** |
| 冻结 YOLOv8n（0.25） | 47 | 122 | 2 | 27.81% | 95.92% | 43.12% | 87.29% | 90.00%（9/10） |

| 方法 | 有检出的正图 | 全码检出的正图 | 误报负图 | 负图误报框／每图平均 | CPU 平均 ms | 中位 ms | P95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 原 OpenCV | 0/39 | 0/39 | 0/274 | 0／0.000 | 175.08 | 187.04 | 211.50 |
| 修复第一版 | 19/39 | 16/39 | 16/274 | 16／0.058 | 416.18 | 419.58 | 503.92 |
| 正式修复第二版，首次 | 23/39 | 21/39 | 16/274 | 16／0.058 | 275.87 | 120.98 | 577.46 |
| 正式修复第二版，复跑 | 23/39 | 21/39 | 16/274 | 16／0.058 | 485.73 | 487.66 | 593.26 |
| 冻结 YOLOv8n（0.25） | 37/39 | 37/39 | 73/274 | 108／0.394 | 218.05 | 228.08 | 256.83 |

第二版整图通过 42 个候选，局部通过 53 个，使用 1,160 个标准窗口和 3,571 个细窗口。合并去掉 46 个重复框，评价转换未丢框。最终 49 个框中有 42 个以整图为代表、7 个以局部为代表，分别贡献 22 和 7 个 TP。局部策略在最终结果里提供了实际独立检出。

在固定 YOLO 工作点下，第二版的精确度、F1 和负样本误报表现更好。总体召回少 18 个 TP，小码召回少 7 个 TP。两次完整执行的 313 张预测框、四角、来源及 IoU 匹配逐图一致。两次耗时有明显波动，平均和 P95 均高于 YOLO 历史记录，不能根据首次的较低中位数认定速度占优。完整墙钟耗时分别为 97.06 和 167.57 秒，包含输入核对、预热和文件导出。 复跑指标（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_03_repeat/metrics.json`，未纳入公开包） · 逐图复现核验（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/final_reproducibility.log`，未纳入公开包）

### 七张真实样本与单元测试

| 样本 | GT | 原生四角／几何通过 | 最终框 | TP | 已匹配 IoU |
| --- | ---: | ---: | ---: | ---: | --- |
| Special_0001.jpg | 1 | 3／3 | 1 | 1 | 0.9383 |
| Special_0002.tif | 0 | 0／0 | 0 | 0 | — |
| Special_0004.tif | 0 | 0／0 | 0 | 0 | — |
| Special_0005.tif | 1 | 0／0 | 0 | 0 | — |
| Special_0022.tif | 1 | 3／3 | 1 | 1 | 0.9844 |
| Special_0042.tiff | 1 | 1／1 | 1 | 0 | — |
| Special_0224.jpg | 4 | 9／9 | 4 | 4 | 0.9793、0.9651、0.9512、0.9331 |

七张共 8 个真值，第二版匹配 6 个。两张负样本都无框。角点返回结构、缩放及局部偏移、边缘裁剪与非法输入、去重和来源、真检测的空白与多码图五项单元测试均通过。合成多码测试同时验证稳定编号、遮盖选区可用和输入像素未被改写。真实多码中的局部补检框 IoU 为 0.9793，未见影响匹配的坐标偏移。正式 CLI 读取 Special_0001 原图后返回 `Q001`，选中后生成 3,196 个遮盖像素。 七图正式原生追踪（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/repaired_samples_v2/native_trace.json`，未纳入公开包） · 单元测试日志（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/unit_tests_v2.log`，未纳入公开包） · 正式 CLI 日志（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/cli_smoke_final.log`，未纳入公开包）

### 典型案例

- **多码成功**。Special_0224.jpg 整图命中三个码，局部补齐第四个。 框对照（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_02/visuals/evidence_Special_0224.png`，未纳入公开包）
- **局部小码**。Special_0218.jpg 的 26.9 px QR 和 Special_0223.jpg 的 24.6 px QR 来自局部，IoU 分别为 0.9128 和 0.9207。后者另一个 24.1 px QR 仍漏检。 Special_0218（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_02/visuals/evidence_Special_0218.png`，未纳入公开包） · Special_0223（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_02/visuals/evidence_Special_0223.png`，未纳入公开包）
- **误检**。无 QR 的 Special_0102.jpg 被返回一框，与该图 PDF417 的人工外接框 IoU 约 0.48，属于其他条码附近的错误定位。 误检对照（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_02/visuals/case_zvz_val_0096.png`，未纳入公开包）
- **漏检**。Special_0005.tif 的 11.8 px 小码在全部尝试中均无候选。Special_0042.tiff 有一个几何合法框，但与真值 IoU 仅约 0.004，因此同时计 FP 和 FN。 小码漏检（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_02/visuals/case_zvz_val_0004.png`，未纳入公开包） · 偏离真值（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_02/visuals/case_zvz_val_0037.png`，未纳入公开包）

新对照总览（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_02/visuals/overview.png`，未纳入公开包） · 完整预测 JSON（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_02/predictions.json`，未纳入公开包） · 指标 CSV（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_02/metrics.csv`，未纳入公开包） · 全量运行日志（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/full_02/run.log`，未纳入公开包）

## 比较口径和复现

所有完整评价均以训练时的清单哈希核对冻结验证集和原有 GT。使用原图像素、矩形 IoU ≥0.50 和同图一对一匹配。小码沿用人工四边形最短边 <32 px。负样本全部进入评价。YOLO 的 0.25 工作点和 AP50 均来自第一轮预测缓存，未加载或训练模型。OpenCV 无置信分数，AP50 留空。CPU 计时为四线程、预热后测单图定位和框转换，不包含图片读取及真值匹配。YOLO 和旧 OpenCV 为历史同机记录。

从项目根目录在 PowerShell 执行，新输出目录必须未使用。

```powershell
$qr = '.\experiments\qr_detection'
$cache = "$qr\comparisons\zvz_v8n_vs_opencv_01\predictions.json"
& .\.venv\Scripts\python.exe -B "$qr\test_qr_repair.py"
& .\.venv\Scripts\python.exe -B "$qr\evaluate_opencv_repair.py" --sample --output "$qr\analysis\repair_samples_repeat"
& .\.venv\Scripts\python.exe -B "$qr\evaluate_opencv_repair.py" --full --output "$qr\analysis\repair_full_repeat"
& .\.venv\Scripts\python.exe -B "$qr\qr_repair_probe.py" --original-full --comparison $cache --output "$qr\analysis\repair_original_native_repeat.json"
```

正式 QR 源码修改前 SHA-256 为 `bb101376fb4939312bb59a51e98518d0666d5efa9bec40e5afd2a0b8febffbb6`，最终为 `07fcfefe8f7e5a6974319f32b14a13514e69a7ff22f8f7ca2e650c03e5dadf7e`。已经复核人脸算法、两份原始划分、best.pt、last.pt 以及第一轮预测和指标的前后 SHA-256 一致。原图仅被读入。 原版 QR 源码备份（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/qr_detector.original.py`，未纳入公开包） · 正式代码差异（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/source_changes_final.diff`，未纳入公开包） · 完整哈希记录（历史证据位置：`../experiments/qr_detection/analysis/opencv_repair_20261214/source_hashes_final.json`，未纳入公开包）

## 局限

ZVZ Valid 同时用于对照、探针和实现选择，属于开发验证。小码和多码场景的分母有限。报告的指标只衡量定位与重叠，没有测内容解码、隐私遮盖漏失率或外部数据泛化。后续应冻结本次版本，用许可与独立性已核实的数据复查漏检与速度。
