> 历史实验报告归档：日期、阶段结论和命令仅反映当时状态，不作为本次工程验收。未打包的原始数据证据仅标记原位置；不得运行训练/全量评价命令。

# PhotoGuard_A FN 失败归因审查

2026-12-15；范围：WIDER Val 诊断，CPU 定向重放，模型与生产设置冻结。MEASURED=真实缓存/前向输出及精确一致性；DERIVED=匹配、计数、分组和成本公式；INFERRED=机制解释或可行性判断；所有建议均标为 INFERRED（未执行）。

## 三个问题的答案

DERIVED：7,951 个 FN 中，D 定位不足 4,686，C NMS 抑制 3,081；A 极弱/无近邻 157，B 低于 score floor 9，E 一对一邻脸竞争 18。主要瓶颈不是置信度仍然过高。

INFERRED：本轮首选 `scale_aware_augmentation`。下一轮若训练，具体做 F5 两臂受控试验：同一官方初始化、同一 Train 拟合集和更新数，只改变尺度/上下文裁剪，保留全图与负例曝光。不能把本轮局部放大效果称为训练收益。详见 FACE_NEXT_OPTIMIZATION_PLAN.md。

## 冻结基线独立复核（DERIVED）

从完整缓存重新执行独立贪心匹配，而非复制报告数值：3226 图 / 39112 有效 GT；TP=31161，FN=7951，FP=7342435；目标级 R=79.67%，小脸 R=73.64%，重遮挡 R=57.80%。FN 图=952。核对既有 summary 后全部精确一致。

模型 SHA256 `4e108f67666a3af5bdc4b7e5bf44e18f19b030a5f4b4f988d0ea996413481a4c`；GT manifest `91f8ab32e719d12b41e8040149250463825e7d31ac1326833bbc3d7a04f2f938`；完整低阈值缓存 `14743cee73128d87108fc65f219842ed03d1d8ebf348e0edd9098aad0cde5863`。这些是本轮读取核验值。

正式评价不变：原分辨率、右下补32、ORT CPU FP32单线程；score=√(cls_sigmoid×obj_sigmoid)，不重复 sigmoid；score floor=.001；每视图及映射后 NMS=.3、无 top-K；IoU≥.5、按分数排序的一对一匹配；重复框先计 FP，之后才考虑 ignore 中性。

## 追踪完整性（MEASURED）

全部 952 张 FN 图片定向重放，最终预测的数组形状、顺序、每一个 float32 框坐标和 score 与历史缓存 `np.array_equal` 精确相同后才接纳。952图通过；未用最终缓存臆测 pre-NMS。

candidate_traces/*.npz 保存每个 stride 的所有解码候选（含 score<.001）、原坐标、score、stride，以及筛分和两次 NMS 保留索引。traces.sqlite 保存与每个 GT 关联的诊断与抑制边。stage1 使用裁剪前几何，stage2 使用裁剪后几何；抑制框取实际 OpenCV 保留序列中首个先行且 IoU>.3 的框。

DERIVED：有效候选相关抑制边 9,559 条，stage 分布 {'1': 9550, '2': 9}；无法找到实际抑制框的边=0。推理重放以两个独立分片加速，每次前向仍单线程；其耗时不是隔离负载的性能基准。

## 逐实例归因（DERIVED）

|主类|FN数|占全部FN|
|---|---|---|
|A_no_nearby_candidate|157|1.97%|
|B_below_score_floor|9|0.11%|
|C_NMS_suppression|3081|38.75%|
|D_localization|4686|58.94%|
|E_matching_competition|18|0.23%|
|F_engineering_unresolved|0|0.00%|

主类是互斥操作定义，非对潜在网络原因的完整因果证明：

- A：所有原始解码候选的最大 IoU<.1，表示连很弱的近邻候选都没有；不等于网络完全没有输出。

- D：原始最大 IoU∈.1,.5)，存在接近框但没有合格定位。A+D 合起来是“任何分数下都缺 IoU≥.5 候选”；这是比“A类”更广的能力缺口。

- B：存在原始 IoU≥.5 候选，但没有分数≥.001的合格候选。

- C：NMS前有 score≥.001、IoU≥.5 候选，最终没有任何 IoU≥.5 框；记录具体抑制链。

- E：最终有 IoU≥.5 框，但基线一对一匹配被其他有效 GT 占用；这证明匹配竞争，不能仅凭“人多”把所有 FN 都归入 E。

- F：工程/标注/映射未决证据类别。精确重放与当前规则下未识别此类数值故障，并不代表人工证实所有 GT 语义正确。

密集上下文、遮挡、模糊、姿态是可共现的独立标签，详见交叉 CSV。

A+D=4843 个，任何分数下都没有 IoU≥.5 定位；可在 NMS 前找到合格且过floor候选的 FN=3099。这些计数是潜在恢复上界，不是新方法实际 TP。

## IoU 诊断（DERIVED；不改变正式IoU=.50）

|诊断IoU|所有原始候选可达FN数|过floor|NMS1后|NMS2后|
|---|---|---|---|---|
|0.1|7794|7794|7742|7742|
|0.3|6612|6610|6047|6044|
|0.5|3108|3099|27|18|
|0.7|691|679|11|7|

分母固定为基线7,951个FN，表中是逐GT候选存在性，不做一对一，绝不是另一套正式 Recall。IoU=.7 只是定位诊断。

## 困难因素（DERIVED）

小脸 FN=7427（93.41%），其中 tiny FN=4662（58.63%）。小于 stride8 的 FN=3414。因素共现，不能从比例直接推断因果。

|size_group|GT|FN|Recall|占全部FN|
|---|---|---|---|---|
|10-32|18932|2765|85.40%|34.78%|
|32-96|8606|437|94.92%|5.50%|
|<10|9247|4662|49.58%|58.63%|
|>=96|2327|87|96.26%|1.09%|

|occlusion|GT|FN|Recall|占全部FN|
|---|---|---|---|---|
|0|23428|2339|90.02%|29.42%|
|1|7097|1988|71.99%|25.00%|
|2|8587|3624|57.80%|45.58%|

|pose|GT|FN|Recall|占全部FN|
|---|---|---|---|---|
|0|37475|7517|79.94%|94.54%|
|1|1637|434|73.49%|5.46%|

|blur|GT|FN|Recall|占全部FN|
|---|---|---|---|---|
|0|5365|277|94.84%|3.48%|
|1|10378|701|93.25%|8.82%|
|2|23369|6973|70.16%|87.70%|

|illumination|GT|FN|Recall|占全部FN|
|---|---|---|---|---|
|0|36832|7672|79.17%|96.49%|
|1|2280|279|87.76%|3.51%|

pose=0/1 按原标注常规/非典型姿态分组，不是精确正面角度。illumination=1 表示异常光照，不能直接命名为弱光；未额外编造亮度标签。expression/invalid 等原属性也在逐实例文件中；有效 GT 的 invalid 均为0。

尺寸×遮挡：

|size_group|occlusion|GT|FN|Recall|占全部FN|
|---|---|---|---|---|---|
|10-32|0|11811|1004|91.50%|12.63%|
|10-32|1|3405|598|82.44%|7.52%|
|10-32|2|3716|1163|68.70%|14.63%|
|32-96|0|6606|130|98.03%|1.64%|
|32-96|1|806|78|90.32%|0.98%|
|32-96|2|1194|229|80.82%|2.88%|
|<10|0|2963|1160|60.85%|14.59%|
|<10|1|2755|1302|52.74%|16.38%|
|<10|2|3529|2200|37.66%|27.67%|
|>=96|0|2048|45|97.80%|0.57%|
|>=96|1|131|10|92.37%|0.13%|
|>=96|2|148|32|78.38%|0.40%|

密度按同图有效 GT 数：ordinary<20，dense=20–99，extreme≥100，仅为本轮显式定义的计数代理。

|density_group|GT|FN|Recall|占全部FN|
|---|---|---|---|---|
|dense|12760|2455|80.76%|30.88%|
|extreme|14344|4242|70.43%|53.35%|
|ordinary|12008|1254|89.56%|15.77%|

周边密度另定义为GT中心4×sqrt(raw area)半径内其他有效GT数，见 local_density_analysis.csv、size_local_density_analysis.csv。半径随目标大小变化，组间比较需要同时看尺寸交叉，不能声称消除了混杂。

|local_density_group|GT|FN|Recall|占全部FN|
|---|---|---|---|---|
|0_neighbors|5035|1145|77.26%|14.40%|
|1-4_neighbors|18924|4326|77.14%|54.41%|
|5plus_neighbors|15153|2480|83.63%|31.19%|

完整三维尺寸×遮挡×密度统计在 size_occlusion_density_analysis.csv，不把同一个FN重复计入主类总量。

## 诊断干预（MEASURED + DERIVED）

相同256原像素上下文裁剪的1×/2×对照，共 27 个分层 FN。post IoU≥.5 候选存在数 5→14；新增 11，丢失 2。不是全量 Recall，也不证明增强训练一定有效；从全图到裁剪还改变上下文，只有同裁剪1×和2×持有相同源上下文。诊断Val图片绝不进入训练或增强数据。

24张分层FN图后处理反事实，权重/输入候选相同，仅独立诊断中改变NMS：

|方法|图数|GT|TP|FN|FP|FP/图|
|---|---|---|---|---|---|---|
|frozen_hard03|24|2295|1613|682|95286|3970.25|
|hard05|24|2295|1732|563|157586|6566.08|
|linear_soft03|24|2295|1775|520|127274|5303.08|

上述子集偏向FN图，不代表全Val增益；Soft-NMS改变score分布，不能把0.001数值当作原置信度校准。没有把该结果写回原评价或正式算法。

## 最严重失败图片与分层人工复核

|image_id|GT|TP|FN|FP|
|---|---|---|---|---|
|wider_val:35--Basketball/35_Basketball_basketballgame_ball_35_479.jpg|581|115|466|10968|
|wider_val:2--Demonstration/2_Demonstration_Demonstration_Or_Protest_2_476.jpg|685|408|277|3881|
|wider_val:2--Demonstration/2_Demonstration_Demonstration_Or_Protest_2_687.jpg|708|452|256|7579|
|wider_val:35--Basketball/35_Basketball_basketballgame_ball_35_375.jpg|512|288|224|8387|
|wider_val:47--Matador_Bullfighter/47_Matador_Bullfighter_matadorbullfighting_47_511.jpg|355|153|202|6952|
|wider_val:2--Demonstration/2_Demonstration_Demonstrators_2_196.jpg|272|78|194|10067|
|wider_val:2--Demonstration/2_Demonstration_Demonstrators_2_307.jpg|274|118|156|6083|
|wider_val:10--People_Marching/10_People_Marching_People_Marching_10_People_Marching_People_Marching_10_69.jpg|601|449|152|5687|
|wider_val:37--Soccer/37_Soccer_soccer_ball_37_583.jpg|280|131|149|4484|
|wider_val:28--Sports_Fan/28_Sports_Fan_Sports_Fan_28_7.jpg|347|209|138|5064|

representative_cases/ 按尺寸×遮挡×密度各非空格以固定hash选择一例，再补主类代表，最多48例；生成原图/最终框/原始候选三联图和每页12例的联系表。红=GT，青=最佳post框，紫=最佳raw框，绿=被抑制合格框，橙=抑制框。选样不是总体抽样估计。最严重图片清单独立保留，未只挑有利样本。

![分层联系表（历史证据位置：`../experiments/face_detection/outputs/analysis/fn_failure_audit/representative_cases/contact_sheet_1.jpg`，未纳入公开包）

## 证据缺口与边界

INFERRED：定位不足可能来自输入尺度、stride/特征分辨率、可见信息不足或训练分配等；本轮未做梯度/特征因果消融，不能声称已逐项分解它们。FN自带弱标注和密度相关性，未进行人脸身份识别、特征提取或人脸聚类；仅用框几何与原属性，本地处理，没有上传任何图片。

B类基于真实低于floor的网络输出，非缓存外推；数值几乎为零的任意候选仍不能视为真实语义目标。F=0只是没有发现当前数值链路异常；标注侧后头部、未知隐私定义仍需人工复核，但不得借此删GT。

未测真实隐私保护成功率。未做训练、未覆盖模型/历史缓存、未改变生产阈值。Val已用于诊断，不是独立盲测。

## 复现

脚本在 experiments/face_detection/fn_failure_audit/；使用既有 .venv-cu128/Scripts/python.exe。顺序：audit.py prepare；audit.py trace（可--shard 0/1 --shards 2互斥分片、按提交结果恢复）；architecture_probe.py；augmentation_feasibility.py；scale_probe.py；summarize.py；nms_probe.py；generate_reports.py；verify.py。所有结果写入 outputs/analysis/fn_failure_audit/。

## 定位与NMS的交互（DERIVED / INFERRED）

DERIVED：C类代表性合格候选的实际抑制框中，81 个可证实与另一有效GT IoU≥.5；它们作为密集干扰副标签保留，不能与主类总数重复相加。其余抑制框不满足这个强证据条件，不能全部声称邻脸干扰，可能包含同脸高分但定位更差的框；数值与样例见逐实例和抑制CSV。

|raw最大IoU区间|FN数量|
|---|---|
|[0,0.1)|157|
|[0.1,0.3)|1182|
|[0.3,0.4)|1309|
|[0.4,0.45)|928|
|[0.45,0.5)|1267|
|[0.5,0.7)|2417|
|[0.7,1.00001)|691|

DERIVED：fn_localization_geometry.csv 记录最佳raw框宽/高相对GT比例及中心偏差。它们量化几何误差，不判定标注语义。联系表可见部分高分抑制框的GT IoU略低于.5，候选排序和定位质量可能不一致（INFERRED），值得在训练中记录IoU软标签与分数关系；本轮不另加复杂loss变量。

DERIVED：固定模型、输入和floor=.001，任何只保留/重排/衰减现有候选、而不融合或重新回归坐标的后处理，其基于候选存在性的目标召回上界为(31161+3099)/39112=87.59%；一对一冲突可能进一步降低上界。即使理想NMS也无法单独达到90%，不把这个上界误称为Soft-NMS实测。

24图后处理人工复核负担见 nms_counterfactual_burden.csv，含框数均值/中位/P95/P99及FP/图。样本是FN图片而非全Val，不能据此给出生产工作点。

DERIVED：冻结基线平均 521.41ms、中位 415.67ms、P95 1257.12ms；FP/图 2276.02，框数均值/中位/P95/P99=2285.7/2036.0/4608.2/6664.5。这些来自实际.001历史缓存（当时与离线分析并行），不是本轮隔离负载性能测试。

![失败分类](assets/223061ae_failure_breakdown.png)

![尺寸与遮挡](assets/59e439c9_size_occlusion_heatmap.png)

![候选阶段变化](assets/7096800b_iou_stage_diagnostics.png)
