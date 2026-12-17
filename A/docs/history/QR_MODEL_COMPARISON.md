> 历史实验报告归档：日期、阶段结论和命令仅反映当时状态，不作为本次工程验收。未打包的原始数据证据仅标记原位置；不得运行训练/全量评价命令。

# PhotoGuard_A 二维码检测模型对照

## 目的与数据

比较第一轮迁移学习得到的 YOLOv8n 与 PhotoGuard 当前正式 OpenCV 二维码定位方法。两种方法都读取同一冻结 ZVZ-real-512 Valid，预定全量为 **313 图、49 个 QR、274 张无 QR 图**。39 张图有 QR，其中共有 10 个小码。实跑前复核原始 Train、Valid 清单散列、导出成员和顺序，并核对训练执行时的数据指纹。原始人工四角及两种方法的预测都使用原图像素下的轴对齐外接框。 ZVZ 准备及标注说明（历史证据位置：`QR_TRAINING_READINESS.md`，未纳入公开包）

## 模型与对照方法

YOLO 固定读取 第一轮 best.pt（历史证据位置：`../experiments/qr_detection/runs/zvz_v8n_01/weights/best.pt`，未纳入公开包）。第一轮从 COCO 预训练单类微调，640 输入、batch 8、AdamW、初始学习率 0.001、patience 12、seed 20261213。训练计划 60 epoch，实际 25 epoch，训练日志记录第 13 epoch 为 best。 实参（历史证据位置：`../experiments/qr_detection/runs/zvz_v8n_01/actual.json`，未纳入公开包） · 训练日志（历史证据位置：`../experiments/qr_detection/runs/zvz_v8n_01/train.log`，未纳入公开包）

OpenCV 调用项目正式的 `detect_qr_codes`，依次执行整图 `detectMulti` 和重叠局部补检。源实现配置为 320 px 窗口、25% 重叠、最多 128 个窗口，用多边形 IoU 0.50 合并重复区域并保留整图及补检来源。评价将其输出四角转换为连续坐标的矩形框。两种方法均只评定位。 正式 OpenCV 实现（历史证据位置：`../algorithms/qr_detector.py`，未纳入公开包）

## 指标与计时

- 同图使用 **IoU ≥0.50** 的一对一贪心匹配。YOLO 按置信度从高到低，OpenCV 无置信度时按最大重叠排序。每个真值框最多匹配一次，重复框计 FP。
- YOLO 工作点 **conf=0.25**。使用 640 输入、单图 batch、FP32、NMS IoU 0.70、每图最多 300 个检测、class-aware NMS。AP50 另以最低分数 0.001 获取候选并做 101 点插值。OpenCV 的 AP50 留空。
- 小码沿用 **原始标注四边形最短边 <32 px**。负样本误报同时报告误报图片数、误报框数和每张负图的平均误报框数。
- 两种方法默认用同一 CPU、配置 4 线程。预热后逐图记录检测入口耗时，包括框转换和 YOLO 的工作点 NMS。图像读取、模型加载、IoU 匹配、作图和 YOLO 低分 AP 预测另计。
- 案例图采用绿色真值、红色漏检真值、青色匹配预测与橙色误检预测。按实际匹配自动收集成功、漏检、误检和小码案例。表述依据是输出框、置信度、IoU 和匹配关系，拍摄条件与训练分布等成因需人工核看。

## 运行结果

<!-- QR_COMPARISON_RESULTS_BEGIN -->

**完整 Valid 评价**。实际评价 313 张图、49 个 QR、274 张负图和 10 个小码。
训练运行 `zvz_v8n_01` 完成 25 个 epoch，日志中的 best epoch 为 13。训练配置为 640 输入、batch 8、AdamW、lr0 0.001、patience 12、seed 20261213。本次使用的 best.pt SHA-256 为 `5d61d94e583daa10f62a4e00983fdf84ff7e79647e5330ba778feabf309cfc27`。
两种方法使用 CPU 单图计时，线程数配置为 4。YOLO 工作点 0.25，NMS IoU 0.70，max_det 300，class-aware NMS，FP32。AP 单独在置信下限 0.001 运行。

| 方法 | Precision | Recall | F1 | AP50 | TP | FP | FN | 小码 Recall | 负图误报图／总数 | 负图误报框 | 负图每图误报框 | 平均 ms | 中位 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| YOLOv8n | 27.81% | 95.92% | 43.12% | 87.29% | 47 | 122 | 2 | 90.00% (9/10) | 73/274 | 108 | 0.394 | 218.05 | 228.08 |
| PhotoGuard OpenCV | 0.00% | 0.00% | 0.00% | — | 0 | 0 | 49 | 0.00% (0/10) | 0/274 | 0 | 0.000 | 175.08 | 187.04 |

### 小码与负样本

- YOLOv8n 漏检 1/10 个小码，73/274 张负样本有误报（26.64%）。
- PhotoGuard OpenCV 漏检 10/10 个小码，0/274 张负样本有误报（0.00%）。

### 案例与定位证据

检测对照总览（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/visuals/overview.png`，未纳入公开包）

- **两种方法均成功**
  - 本次运行未出现符合条件的样本。
- **YOLO 成功示例**
  - YOLO TP 1／FP 0／FN 0。OpenCV TP 0／FP 0／FN 1，GT1（最短边 38.3px）工作点没有输出框。 zvz:ZVZ-real-512/Image/Special_0013.tif（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/visuals/case_zvz_val_0012.png`，未纳入公开包）
  - YOLO TP 1／FP 0／FN 0。OpenCV TP 0／FP 0／FN 1，GT1（最短边 95.8px）工作点没有输出框。 zvz:ZVZ-real-512/Image/Special_0022.tif（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/visuals/case_zvz_val_0019.png`，未纳入公开包）
- **OpenCV 成功示例**
  - 本次运行未出现符合条件的样本。
- **YOLO 漏检**
  - YOLO TP 0／FP 0／FN 1，GT1（最短边 11.8px）工作点没有输出框，AP 候选中有分数 0.008 的重叠框。OpenCV TP 0／FP 0／FN 1，GT1（最短边 11.8px）工作点没有输出框。 zvz:ZVZ-real-512/Image/Special_0005.tif（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/visuals/case_zvz_val_0004.png`，未纳入公开包）
  - YOLO TP 0／FP 0／FN 1，GT1（最短边 53.0px）工作点没有输出框，AP 候选中有分数 0.025 的重叠框。OpenCV TP 0／FP 0／FN 1，GT1（最短边 53.0px）工作点没有输出框。 zvz:ZVZ-real-512/Image/Special_0245.jpg（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/visuals/case_zvz_val_0226.png`，未纳入公开包）
- **OpenCV 漏检**
  - YOLO TP 1／FP 1／FN 0，1 个误报框与所有真值的 IoU <0.50。OpenCV TP 0／FP 0／FN 1，GT1（最短边 47.1px）工作点没有输出框。 zvz:ZVZ-real-512/Image/Special_0001.jpg（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/visuals/case_zvz_val_0001.png`，未纳入公开包）
  - YOLO TP 1／FP 0／FN 0。OpenCV TP 0／FP 0／FN 1，GT1（最短边 38.3px）工作点没有输出框。 zvz:ZVZ-real-512/Image/Special_0013.tif（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/visuals/case_zvz_val_0012.png`，未纳入公开包）
- **YOLO 误检**
  - YOLO TP 0／FP 1／FN 0，无 QR 真值图上输出 1 个框。OpenCV TP 0／FP 0／FN 0。 zvz:ZVZ-real-512/Image/Special_0002.tif（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/visuals/case_zvz_val_0002.png`，未纳入公开包）
  - YOLO TP 0／FP 1／FN 0，无 QR 真值图上输出 1 个框。OpenCV TP 0／FP 0／FN 0。 zvz:ZVZ-real-512/Image/Special_0004.tif（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/visuals/case_zvz_val_0003.png`，未纳入公开包）
- **OpenCV 误检**
  - 本次运行未出现符合条件的样本。
- **小二维码对比**
  - YOLO TP 0／FP 0／FN 1，GT1（最短边 11.8px）工作点没有输出框，AP 候选中有分数 0.008 的重叠框。OpenCV TP 0／FP 0／FN 1，GT1（最短边 11.8px）工作点没有输出框。 zvz:ZVZ-real-512/Image/Special_0005.tif（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/visuals/case_zvz_val_0004.png`，未纳入公开包）
  - YOLO TP 1／FP 1／FN 0，1 个误报框与所有真值的 IoU <0.50。OpenCV TP 0／FP 0／FN 1，GT1（最短边 21.9px）工作点没有输出框。 zvz:ZVZ-real-512/Image/Special_0042.tiff（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/visuals/case_zvz_val_0037.png`，未纳入公开包）

### 原始证据

原始预测（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/predictions.json`，未纳入公开包） · 指标 JSON（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/metrics.json`，未纳入公开包） · 指标 CSV（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/metrics.csv`，未纳入公开包） · 案例索引（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/cases.json`，未纳入公开包） · 运行日志（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/run.log`，未纳入公开包）

<!-- QR_COMPARISON_RESULTS_END -->

## 工程冒烟

2026-12-14 通过 PowerShell 完成两次各 6 图的 CPU 冒烟，两次合计覆盖 8 张不同图片。最近一次输出了预测 JSON、指标 JSON/CSV、案例图和完整日志。两次取样中的 OpenCV 均无预测框，另外用内存生成的 QR 正例核实正式实现的整图与局部检测均返回候选，合并后保留一个框。合成图未计入评价。IoU 边界、一对一匹配、无置信分数时 AP 留空、主报告仅首次发布的检查均通过。 最近一次冒烟报告（历史证据位置：`../experiments/qr_detection/comparisons/smoke_20261214_02/REPORT.md`，未纳入公开包）

根据两次冒烟的单图计时和启动开销，默认 CPU 4 线程下全量预计 **3–5 分钟**，包含 YOLO 的额外 AP 推理和导出时间。全量耗时待实测。

## 局限与后续

ZVZ Valid 已用于早停和选 best，结果是开发验证对照。49 个 QR 实例中仅 10 个小码，小码每多检出一例会改变 10 个百分点。CPU 耗时随线程和图片复杂度变化，摘要同时报告平均数和中位数。下一步可依据误报图、漏检 IoU 和原始候选逐例核查，并在许可和独立性已确认的外部数据上复验固定配置。

## 手动启动

从 PhotoGuard_A 项目根目录执行。重复运行使用不同的 `-Name`，每次生成独立的指标、原始预测、案例图和日志。

```powershell
powershell -ExecutionPolicy Bypass -File .\experiments\qr_detection\run.ps1 -Mode Compare -Name zvz_v8n_vs_opencv_01
```
