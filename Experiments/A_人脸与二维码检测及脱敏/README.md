# A：人脸与二维码检测及脱敏实验材料

收录已有实验记录、真实指标、统计图表及评测源码。本次仅整理与离线校验，没有重新训练、模型推理或参数优化。正式应用见 [PhotoGuard/A](../../PhotoGuard/A/README.md)。

## 材料导航

| 内容 | 入口 |
| --- | --- |
| 数据来源、划分及授权边界 | [历史审计](archive/docs/history/DATASET_AUDIT.md)、[本地准备](local/docs/DATASET_PREPARATION.md)、[计数证据](local/docs/dataset_audit_evidence/) |
| 人脸 F0–F7 | [完整报告](archive/docs/history/FACE_FINAL_REPORT.md)、[中期比较](archive/docs/history/FACE_EXPERIMENT_ANALYSIS.md)、[F5](archive/docs/history/FACE_F5_FINAL_ANALYSIS.md)、[F6](archive/docs/history/FACE_F6_INFERENCE_OPTIMIZATION.md)、[F7](archive/docs/history/FACE_F7_THRESHOLD_ANALYSIS.md)、[原始汇总及评价源码](local/experiments/face_detection/) |
| 二维码 OpenCV、YOLO V1/V2 | [对照报告](archive/docs/history/QR_MODEL_COMPARISON.md)、[OpenCV修复](archive/docs/history/QR_OPENCV_REPAIR_REPORT.md)、[阈值研究](archive/docs/history/QR_THRESHOLD_ANALYSIS.md)、[训练CSV、曲线和评价源码](local/experiments/qr_detection/) |
| 后处理及开发回归 | [12/25反馈](archive/docs/C_FEEDBACK_RESULTS_20261225.md)、[文字误报](archive/docs/QR_TEXT_FALSE_POSITIVE_FIX_20261227.md)、[12/28困难目标](archive/docs/CHALLENGE_REPAIR_20261228.md)，均附JSON |
| 脱敏、Mask扩张及失败案例 | [集成报告](archive/docs/EXPERIMENT_AND_INTEGRATION_REPORT.md)、[缓存分析](archive/docs/evidence/cache_regression.json)、[端到端记录](archive/docs/evidence/e2e.json)、[失败记录](archive/docs/evidence/synthetic_failure.json)、[本地脱敏记录](local/outputs/stage2_tests/validation.json) |
| 已完成UFDD400 + BoofCV400 | [评价边界和结果](EXTERNAL_EVALUATION.md)、[原始记录与分组图表](local/experiments/final_independent_test_400/) |
| 已有事后诊断 | [两图诊断范围](POST_TEST_DIAGNOSTIC.md)、[原始结果](local/experiments/face_reliability_ablation/results/) |
| 指标总表、历史图表与工具 | [CSV](metrics_summary.csv)、[图表](archive/docs/history/assets/)、[工具](archive/tools/)、[测试](archive/tests/) |

## 数据集、口径与适用范围

| 阶段 | 数据与分母 | 评价及限制 |
| --- | --- | --- |
| F0–F4、早期统一比较 | WIDER Train 12,876图；官方Val 3,226图/39,112有效GT | Val参与工作点选择，非独立测试；F0为OpenCV整数框流程，后续统一评价为浮点框 |
| F5、F7 | WIDER Train内部fit 11,689图 / dev 1,187图/10,748有效GT | IoU≥0.50，ignore中性，一对一匹配；dev参与选点。F6仅完成固定40图，无完整dev结果 |
| QR V1/V2 | ZVZ-real-512：训练607图/97 QR；验证313图/49 QR（10小码、274负图） | IoU≥0.50；验证集参与模型及阈值选择。原生最佳轮次PR与固定阈值分别报告 |
| 12/25–28回归 | 57张标注反馈；63张ZVZ候选审核子集；30张困难反馈 | 前两者IoU≥0.30，困难反馈IoU≥0.50；分别是开发回归、缓存重放、实跑前后对照，不能当作独立测试 |
| 最终外部评价 | UFDD400图/632脸；BoofCV400图/913 QR | IoU≥0.50；项目训练/验证去重、历史开发接触及两张有限留出见[专页](EXTERNAL_EVALUATION.md) |

F0/F1共用权重，F4是官方初始化对照，F5有两条训练臂，F6/F7为推理策略；阶段编号不代表八个独立训练模型。F2/F3/F5未稳定超过对应官方初始化对照，保留负面结果。F7内部dev融合为TP9280/FP16840/FN1468，Recall=86.34%，不等于当前应用的外部成绩。

QR V2在ZVZ验证固定.25为TP48/FP71/FN1，固定.025为TP49/FP277/FN0；原生PR工作点独立。12/28的63图缓存重放为TP45/FP8/FN4，不能替代313图重推理。30张困难反馈实跑人脸5/47→21/47、QR 1/16→13/16，仍有漏检和误报。

Precision=TP/(TP+FP)，Recall=TP/(TP+FN)，F1=2TP/(2TP+FP+FN)，FP/image=FP/图片数。各阶段小目标、ignore、匹配顺序及零分母规则以原始协议为准。历史F7是连续矩形并集覆盖，外部测试是实际像素Mask；覆盖率、检测Recall和脱敏强度分别报告，不互相替代。

## 来源与复核

`archive/`的99个文件逐字节恢复自[d300ecfddfebc2b76de07973e05be9befc321dd2](https://github.com/luyian2006/photoGuard/tree/d300ecfddfebc2b76de07973e05be9befc321dd2/A)，原路径及Git blob SHA见[archive_sources.json](archive_sources.json)。`local/`是用户本地PhotoGuard_A的白名单补充，原路径、字节数与SHA256见[local_sources.json](local_sources.json)。历史日期、旧结论及“未纳入公开包”等文字保持原样，本README与清单反映本次实际收录情况。

`metrics_summary.csv`保留整理脚本原有行的数值，补齐本次取得的WIDER Val summary和QR原生训练CSV引用，追加外部评价。训练CSV与固定阈值分开核验。历史相对链接与命令依赖当时原工程上下文；评测源码仅供复核实现，不覆盖正式应用。

在本目录运行 `python verify_results.py`。仅用Python标准库核对历史计数及派生指标、400+400逐图汇总、留出分组、诊断N/A边界及来源哈希；不运行模型，也不能独立证明标注质量或数据无泄漏。

未上传原始或变换后数据集标注、真实照片、含原图案例/拼图、模型权重、预测数据库、虚拟环境和缓存。保留公共数据ID对应的逐图统计与无原图内容的统计图。上游预训练逐图名单及部分图片权利仍不明确，限制按原审计披露。
