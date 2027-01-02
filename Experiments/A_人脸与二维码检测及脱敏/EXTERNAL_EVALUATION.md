# 已有外部评价：UFDD400 + BoofCV400

本地final_independent_test_400已有400+400图完成结果，本次仅读取核对。正式代码版本为`0c6fff8c27e717644f6af31d94caf9843cfc7fbf`，CPU FP32；模型哈希、参数及配额见[配置](local/experiments/final_independent_test_400/frozen/config.json)。不将其他版本结果归入本评价。

## 数据与独立性

UFDD原库核实6,424图/10,895脸；从先前冻结1000图按场景配额保留400图，178正图、222负图、632目标（283小脸）。97张兼容完成记录迁入400图方案，原1000图全量评价未完成，不能称已完成千图复测。已排除已知历史开发图与确认的WIDER同源项，仍存在域级开发偏差及未知预训练来源。

BoofCV原562图中536图有定位标注，排除26张无定位标注图；seed=20261231按场景比例取400图，均为正图，共913 QR，270单码图/130多码图；无小码、无完整负图，相关指标为N/A。lots场景5图贡献300目标，分场景结果单列。

项目记录未在所选BoofCV与ZVZ源图、实际训练/验证输入之间检出文件哈希、像素哈希及pHash距离≤7重叠候选；不排除其他变换同源或未知预训练接触。BoofCV存在历史开发反馈和同场景关联，**400张不是完全未接触开发的盲测**。两张未检出已知开发接触的有限留出单列，不能凭两样本推断广泛泛化。见[审计汇总](local/experiments/final_independent_test_400/audit/summary.json)及[去重复核](local/experiments/final_independent_test_400/audit/profile_validation.json)。UFDD逐图图片权利和BoofCV ZIP授权有未明确部分，不公开原图与坐标标注。

## 真实结果

| 数据 | 图/GT | TP/FP/FN | Precision | Recall | F1 | FP/图 |
| --- | --- | --- | --- | --- | --- | --- |
| UFDD | 400/632 | 235/120/397 | 66.20% | 37.18% | 47.62% | 0.300 |
| BoofCV全部 | 400/913 | 708/206/205 | 77.46% | 77.55% | 77.50% | 0.515 |
| BoofCV有限留出（包含于全部） | 2/2 | 1/0/1 | 100.00% | 50.00% | 66.67% | 0.000 |

UFDD小脸Recall=22/283=7.77%，负图误报率=24/222=10.81%。全选最终候选、Mask expand=4，UFDD逐GT平均覆盖49.35%，≥95%覆盖293/632=46.36%；BoofCV为94.62%、857/913=93.87%。FP也可贡献覆盖，覆盖不等于IoU命中或匿名化成功率。

检测平均/中位/P95秒数：UFDD为28.3774/31.8343/40.7792，BoofCV为2.7806/2.4833/4.0585。仅计公共detect及其后处理，排除读取、EXIF、加载、预热、匹配、Mask、写盘和等待。

## 协议与材料

同类别原图轴对齐bbox、IoU≥0.50，一对一贪心匹配；人脸按公开confidence降序，QR公开confidence=None时保留正式空间顺序。QR GT bbox取校正后四角包围盒，覆盖用真实四边形光栅。小脸按bbox面积<32²，小QR按多边形最短边<32；尺度分组另按面积平方根。全目标检出率以正图为主分母（允许FP），包含负图的全图口径另存。UFDD空GT为官方干扰负图。

- [原始汇总](local/experiments/final_independent_test_400/runs/final/summary.json)
- [人脸逐图计数、分组与统计图](local/experiments/final_independent_test_400/runs/final/face/)
- [QR逐图计数、分组、统计图与有限留出](local/experiments/final_independent_test_400/runs/final/qr/)
- [匹配与指标源码](local/experiments/final_independent_test_400/metrics.py)

未测人工取消候选后的覆盖、二维码不可解码率或人脸重新识别风险。跨WIDER/ZVZ与UFDD/BoofCV的变化同时含分布、工作点及后处理差异，不能视作单项优化的因果收益。
