> 历史实验报告归档：日期、阶段结论和命令仅反映当时状态，不作为本次工程验收。未打包的原始数据证据仅标记原位置；不得运行训练/全量评价命令。

# PhotoGuard_A 人脸检测专项实验报告（阶段性）

日期：2026-12-08（Asia/Shanghai）。结论：**NEEDS REVISION / 实验尚未完成**。完成数据核查及原始冻结流水线的全量验证集基线；未得到训练后的模型，不能回答改进是否有效。所有指标为本机实际预测计算所得（DERIVED）；预测和耗时为 MEASURED。

## 1. 阶段状态与门禁

|阶段|状态|证据或阻塞|
|---|---|---|
|1 数据与环境|WIDER 技术核查通过；独立测试阻断|data_audit.json；UFDD 逐图许可未解决|
|2 原始基线|冻结流水线全量完成|3226 图 predictions.jsonl；配置、日志、评价自检齐全；完整低分范围 AP 未测|
|3 官方工程兼容性与试运行|未通过，未进行梯度更新|源码/权重获取尚未成功；架构、权重映射、训练 ignore 语义未完成本地验证|
|4 正式训练|未启动|阶段3门禁未通过|
|5 统一对照实验|未完成|B组不存在；UFDD 未放行|
|6 报告|已生成阶段性报告|不冒充最终实验完成|

## 2. 数据审计

训练集保留 12,876 图、156,909 有效框、2,423 ignore 框及 4 张合法负例；验证集 3,226 图、39,112 有效框、596 ignore 框。原始训练全量有 2,426 ignore 框，区别来自已隔离图片，不是新增删除。此次逐行对照官方原始标注，检查全部 ZIP 图片成员与清单，重算 ZIP SHA256，与准备报告已确认值一致；验证推理时再次逐图核对文件 SHA256、解码尺寸。没有修改清单或划分。

已保留 train/val/UFDD 之间文件哈希、规范化像素哈希及 group_id 交集均为零。沿用准备阶段完整 pHash≤7 候选检索和20对人工复核证据；这不能证明不存在阈值外的裁剪、换视角或同场景泄漏。

UFDD 6,424 图继续作为冻结候选。原 README 要求逐图遵循作者许可；现有清单含 4,644 张无有效来源 URL、1,780 张仍需原始许可证据。未运行 UFDD 推理、选阈值或训练。WIDER 按已确认的非商业课程研究范围使用。

## 3. 基线协议与可复现性

直接导入正式 `algorithms.face_detector.detect_faces`；原图尺寸、CPU/OpenCV 后端、score=0.8、NMS=0.3、top_k=5000，保留正式整数外包裁剪规则，无测试时增强。模型 SHA256：`8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`；文件 232,589 bytes。OpenCV 读取权重 blob 共 53,104 个数值（包含推理折叠后的权重/偏置，不能直接当作已核验的训练可学习参数量）。

同类别，半开 xyxy 坐标，按置信度降序以 IoU≥0.5 匹配尚未占用的有效目标，一对一；重复命中已占用有效框记 FP。其余预测若与 ignore 框 IoU≥0.5 则中性处理；ignore 不进入 Recall 分母。零面积 ignore 无空间范围。此为项目协议，**不是 WIDER easy/medium/hard 官方 AP**。小脸按原始 xywh 的 sqrt(w×h)<32；中脸32≤尺寸<96，大脸≥96。困难但有效的框全部参与评估。

AP 使用相同预测集的全局 PR 精度包络积分，同分数整体合并。正式输出已在0.8截断，因此记录为 `AP50_score_ge_0.8`；低于0.8的预测未知，完整分数范围 AP50 为 N/A。未修改参数来补写完整 AP，也未在测试集选阈值。后续若另做低阈值诊断，必须独立命名并保留本次冻结结果。

计时采用 perf_counter 包围整个正式函数：含每图模型读取、创建、推理、后处理；排除 ZIP 读取/图像解码，3次预热不计。OpenCV 默认 24 线程。这是生产调用延迟，不是纯神经网络耗时；本次每图测量一次，未测重复运行方差。

## 4. 实际结果

|方案/数据|Precision|Recall|F1|AP50（分数≥0.8）|小脸Recall|均值ms|中位数ms|
|---|---:|---:|---:|---:|---:|---:|---:|
|A 原始冻结模型 / WIDER Val|97.63%|39.39%|56.14%|0.392045|23.73%|202.47|172.67|
|B 项目训练模型|未训练|未训练|未训练|未训练|未训练|未测|未测|
|C 常规采样控制组|未训练|未训练|未训练|未训练|未训练|未测|未测|

TP=15408，FP=374，FN=23704。Precision=TP/(TP+FP)，Recall=TP/(TP+FN)，F1为调和平均。尚无独立测试结果，不能把验证集表现称为独立泛化能力。

|子集（可重叠）|检出|有效GT|Recall|
|---|---:|---:|---:|
|all|15408|39112|39.39%|
|small|6686|28179|23.73%|
|size_lt10|37|9247|0.40%|
|occlusion_2|742|8587|8.64%|
|illumination_0|14291|36832|38.80%|
|blur_2|4092|23369|17.51%|
|dense_ge20|7900|27104|29.15%|
|occlusion_1|1395|7097|19.66%|
|occlusion_0|13271|23428|56.65%|
|size_10_32|6649|18932|35.12%|
|illumination_1|1117|2280|48.99%|
|blur_0|4375|5365|81.55%|
|blur_1|6941|10378|66.88%|
|large|1990|2327|85.52%|
|size_ge32|8722|10933|79.78%|
|medium|6732|8606|78.22%|

dense_ge20 为每图有效人脸≥20的预先定义代理指标；不是官方密集场景类别。遮挡、模糊和光照按原始属性分层，不用模型预测替代真值。

结果分析：高Precision与低Recall同时存在，当前主要问题是漏检。尺寸<10像素仅检出37/9247（0.40%），10–32像素Recall为35.12%，≥32像素为79.78%；小脸内部仍有显著差异，后续不能只看小脸整体均值。重遮挡Recall为8.64%，密集图目标Recall为29.15%。这些子集互相重叠，不能把差异单独归因于遮挡或密度。复杂光照属性组Recall高于普通组，也不能解释成复杂光照有益：尺寸、遮挡和场景构成尚未控制。采样或尺度改进仍需实测验证，特别是尺寸<10的定位信息限制不能靠训练效果假设掩盖。

![基线PR](assets/7816d4a6_baseline_pr.png)

![尺寸Recall](assets/5656adca_size_recall.png)

![耗时](assets/73e8b778_latency.png)

## 5. 成功与失败案例

采用全验证集自动排序选择：TP最多、FN最多、FP最多、重遮挡漏检最多；并列按id排序。不是随机代表样本，也不能用于总体增益论证。绿框=命中GT，红框=漏检GT，蓝框=预测。高FP可能同时涉及定位偏差、标注缺失或背景误检，尚未逐个人工定因。不存在B组，不能分析“提高召回后新增误报”。

### most_true_positives

`wider_val:12--Group/12_Group_Group_12_Group_Group_12_935.jpg`；TP=230, FP=2, FN=79。

most_true_positives（历史证据位置：`../experiments/face_detection/results/most_true_positives.jpg`，未纳入公开包）

### most_misses

`wider_val:2--Demonstration/2_Demonstration_Demonstration_Or_Protest_2_687.jpg`；TP=82, FP=4, FN=626。

most_misses（历史证据位置：`../experiments/face_detection/results/most_misses.jpg`，未纳入公开包）

### most_false_positives

`wider_val:2--Demonstration/2_Demonstration_Demonstration_Or_Protest_2_476.jpg`；TP=94, FP=22, FN=591。

most_false_positives（历史证据位置：`../experiments/face_detection/results/most_false_positives.jpg`，未纳入公开包）

### most_heavy_occlusion_misses

`wider_val:2--Demonstration/2_Demonstration_Demonstration_Or_Protest_2_687.jpg`；TP=82, FP=4, FN=626。

most_heavy_occlusion_misses（历史证据位置：`../experiments/face_detection/results/most_heavy_occlusion_misses.jpg`，未纳入公开包）

## 6. 官方训练工程与模型来源核查

[OpenCV Zoo](https://github.com/opencv/opencv_zoo/blob/main/models/face_detection_yunet/README.md) 指向 [官方训练仓库](https://github.com/ShiqiYu/libfacedetection.train)，并关联历史 `a61a428929148171b488f024b5d6774f93cdbc13` 模型来源。当前官方工程已是新的纯 PyTorch 组织结构，提供 yunet_n/yunet_s checkpoint 入口；**存在入口不等于已经取得、兼容或数值等价**。本机获取过程中发生代理连接失败、DNS失败、GitHub API 429；取得可验证源码和权重前停止训练。

官方说明训练使用 WIDER Face，当前工程标注来自 SCRFD；本地已有旧版说明提及 RetinaFace 重标训练集。因此原始 YuNet 与本次 WIDER Train 有训练域重叠，不能把重新训练当作首次引入 WIDER 数据。2023mar精确训练样本、排除项和逐图训练清单尚未核实；也未取得原始模型对 UFDD 全量无污染的证明，尤其准备阶段发现 UFDD 与 WIDER Train 重复场景。

ONNX 是当前推理产物，未发现可用于恢复该次训练的优化器/调度器/RNG状态。尚未证明它能映射回官方训练图；禁止直接宣称“从 ONNX 续训”。若最终使用合法兼容 checkpoint，应记为预训练初始化；若随机初始化，应记为从头训练，并要求匹配的常规采样控制组。

远程检查当前 [labelv2 解析器](https://raw.githubusercontent.com/ShiqiYu/libfacedetection.train/master/yunet_train/tasks/face/widerface.py) 发现训练模式仅追加有 annotation 的记录，空标注负样本可能被丢弃。它接收的 labelv2 也不等于现有原始 WIDER 属性格式。不能直接把现有清单交给该加载器；适配器需保留4张负例、invalid/ignore、框几何和困难属性，并验证 ignore 不产生背景损失。这些是待解决的兼容性门禁，不是已完成改进。

## 7. 环境与后续预算（计划，未执行）

环境：`{'torch': '2.11.0+cpu', 'cuda_available': False, 'torch_cuda': None, 'python': '3.13.2 (tags/v3.13.2:4f8bb39, Feb  4 2025, 15:23:48) [MSC v.1942 64 bit (AMD64)]', 'platform': 'Windows-11-10.0.26300-SP0', 'gpu': 'NVIDIA GeForce RTX 4060 Laptop GPU, 8188 MiB, 616.56'}`。GPU存在但 torch.cuda.is_available() 为 False；CPU版 PyTorch不能用于GPU训练。需在独立实验环境配置兼容CUDA的PyTorch，不能覆盖正式推理环境。

计划先验证同架构加载/导出及随机输入数值误差、负例/ignore损失测试、32图过拟合与中断续跑；初始假设640输入、batch=8（8GB下需实测）、workers=0，固定seed=20261208，试运行上限15分钟。这些不是实测吞吐预算；必须测得step时间和峰值显存后才决定正式轮数。暂定正式上限2小时/组，若不足以形成有效实验则明确报告不收敛，不能包装为改进失败。

优先只引入小脸加权采样（图像权重由训练GT小脸比例计算，设置上限）这一因素；多尺度作为后续单独消融，避免同时引入多项增强无法归因。C组使用相同初始化、训练步数、优化器与种子，唯一区别为采样。训练只读train；val每轮记录loss/P/R/AP，选择best；latest同时保存模型、优化器、调度器、AMP及全部RNG状态。测试候选完全隔离。

无任何训练epoch、Train/Val Loss、best/latest或B组结果，因此不生成虚构Loss曲线或A/B对照曲线。最终独立对照仍需解决UFDD许可及模型训练数据污染边界。

## 8. 复现与证据

在项目根目录运行：

```powershell
.venv/Scripts/python.exe -u experiments/face_detection/run_baseline.py
.venv/Scripts/python.exe experiments/face_detection/make_report.py
```

第一条复用已保存预测，并校验模型/代码/数据指纹；每图保存，可在实验目录建立 `STOP` 安全停止，删除后续跑。不要同时运行两个实例。`results/config.json`、`data_audit.json`、`evaluator_tests.json`、`predictions.jsonl`、`baseline_metrics.json`、`per_image.json`、`pr_curve.npz`、`case_selection.json` 和 `baseline.log` 为实际证据。正式代码和原权重执行后哈希不变，见 `baseline_gate.json`。
