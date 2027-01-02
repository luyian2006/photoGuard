> 历史实验报告归档：日期、阶段结论和命令仅反映当时状态，不作为本次工程验收。未打包的原始数据证据仅标记原位置；不得运行训练/全量评价命令。

# YOLOv8n 二维码置信度敏感性分析

2026-12-14。仅重读第一轮完整评价缓存，未再次执行模型推理。**AP50 87.29% 和阈值 0.25 的 F1 43.12% 均已复现。**

## 数据和口径

使用冻结的 ZVZ Valid，共 313 张图、49 个 QR、274 张无 QR 图和 10 个小码。源 `predictions.json` 的顶层为 `configuration` 和 `images`。每图含 `id`、`image`、`source`、人工真值 `targets` 及两种方法的 `methods`。YOLO 工作点字段 `predictions` 共 169 框，低分 AP 分支 `ap_predictions` 共 **3,209 框、3,208 个不同分数**。每框含原像素 `xyxy`、`raw_xyxy`、`score` 和 `category_id`。阈值分析从 `ap_predictions` 取框，并用人工真值重新匹配。 第一轮预测缓存（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/predictions.json`，未纳入公开包） · 第一轮指标（历史证据位置：`../experiments/qr_detection/comparisons/zvz_v8n_vs_opencv_01/metrics.json`，未纳入公开包）

缓存框已经过 FP32 单图推理与 class-aware NMS，保存分数下限 0.001、NMS IoU 0.70、每图至多 300 框。分析固定这份后 NMS 候选，按分数 ≥ 指定阈值筛选，使用 **IoU ≥0.50** 的逐图、分数优先、一对一匹配。相同分数的候选在阈值曲线上一起计入。精确度以预测框为分母，召回以人工标注数为分母。小码沿用人工四边形最短边 <32 px，负图误报率为至少出现一个预测框的负图数除以 274。缓存无法恢复已经被 NMS 或分数下限剔除的候选。 匹配实现（历史证据位置：`../experiments/qr_detection/evaluate.py`，未纳入公开包） · 数据与小码定义（历史证据位置：`QR_TRAINING_READINESS.md`，未纳入公开包）

## 实测结果

| 置信度 | Precision | Recall | F1 | TP | FP | FN | 小码 Recall | 负图误报率 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.05 | 12.24% | 95.92% | 21.71% | 47 | 337 | 2 | 90.00%（9/10） | 47.08%（129/274） |
| 0.10 | 17.74% | 95.92% | 29.94% | 47 | 218 | 2 | 90.00%（9/10） | 37.59%（103/274） |
| 0.15 | 21.86% | 95.92% | 35.61% | 47 | 168 | 2 | 90.00%（9/10） | 32.12%（88/274） |
| **0.25** | **27.81%** | **95.92%** | **43.12%** | **47** | **122** | **2** | **90.00%（9/10）** | **26.64%（73/274）** |
| 0.35 | 32.61% | 91.84% | 48.13% | 45 | 93 | 4 | 80.00%（8/10） | 20.07%（55/274） |
| 0.50 | 38.94% | 89.80% | 54.32% | 44 | 69 | 5 | 70.00%（7/10） | 16.06%（44/274） |
| 0.65 | 48.35% | 89.80% | 62.86% | 44 | 47 | 5 | 70.00%（7/10） | 12.04%（33/274） |

从 0.25 降到 0.05 多出 215 个 FP，两种召回均未增加。0.65 是这七个工作点中 F1 最高的一档。与 0.25 相比少 75 个 FP，也少 3 个 TP，其中 2 个是小码。小码分母只有 10，少检出一个就改变 10 个百分点。

## AP50 与 0.25 的 F1

在 313 张图上，低分缓存筛到 0.25 得到的预测列表与原评价单独执行的 0.25 分支**逐图完全相同**。原工作点 122 个 FP 中有 108 个出现在负图。高召回 95.92% 与低精确度 27.81% 的调和平均得到 F1 43.12%。

AP50 对同一 IoU 条件下按置信度排序的精确率–召回率曲线做 101 点插值，复算为 87.2861%。缓存排序中有一处达到 40 TP、6 FP，精确度 86.96%、召回 81.63%。0.25 收入了更多低排名误报，因此该工作点只有 27.81% 精确度。AP50 汇总整个排序，F1 衡量一个固定工作点。两张曲线中的红点统一表示 0.25。

**这些阈值结果来自同一开发验证集。** ZVZ Valid 已用于第一轮早停和选择 best。同集挑选出的工作点不得当作独立测试成绩，本次保留原评价的 0.25 工作点。

## 文件与复跑

阈值 CSV（历史证据位置：`../experiments/qr_detection/analysis/zvz_v8n_vs_opencv_01_threshold_v1/threshold_sweep.csv`，未纳入公开包） · [PR 曲线](assets/2df38ee6_pr_curve.png) · [F1–Confidence 曲线](assets/c13b5c9b_f1_confidence_curve.png) · 曲线点 CSV（历史证据位置：`../experiments/qr_detection/analysis/zvz_v8n_vs_opencv_01_threshold_v1/curve_points.csv`，未纳入公开包） · 审计 JSON（历史证据位置：`../experiments/qr_detection/analysis/zvz_v8n_vs_opencv_01_threshold_v1/summary.json`，未纳入公开包）

在项目根目录运行。每次使用新的输出目录。

```powershell
& .\.venv\Scripts\python.exe -B .\experiments\qr_detection\analyze_thresholds.py --output .\experiments\qr_detection\analysis\threshold_repeat_01
```
