> 历史实验报告归档：日期、阶段结论和命令仅反映当时状态，不作为本次工程验收。未打包的原始数据证据仅标记原位置；不得运行训练/全量评价命令。

# PhotoGuard_A F5 最终训练验收与实验分析

2026-12-16（Asia/Shanghai）。训练验收 **PASS**。结论：在本次1,187张内部dev、单种子三轮预算下，**尺度增强没有超过普通微调，最终交付候选保留B_F4官方初始化模型**，native推理、score≥0.65。未替换生产算法或权重，未启动新训练或全量推理；WIDER Val最终确认尚待用户手动执行。

## 证据及训练公平性

实际读取两臂complete/latest/best/epoch导出、metrics、TRAINING_REPORT及4386条updates日志。每臂3轮、每轮1462更新、总4386；每轮11689图片无放回，最后batch1。逐条验证global_step、每epoch ID排列与seed20261215+epoch期望完全相等，两臂顺序相等。complete内五项文件SHA、latest epoch3/cursor0/history3、loss_count4386、best指标及模型导出SHA全部通过。两臂identity除arm外完全相同；修复查询之前源码/数据/初始化hash与训练identity相同，随后仅查询展示分支发生下述有记录的变更。官方初始化SHA=`9c7c9e14a4d60e57491d77e4d8b0d451bd834f300e05c0dea7fd1f6533817b06`，结构75856参数；fit/dev SHA未改。具体证据见final_analysis/training_acceptance.json、history_before/after.json。

既定选优是FP预算[1,10,50,100,500,.1]下可达Recall的词典序，再比较floor .001 Recall，并列最早；不是按AP/F1。两臂best均来自第3轮（已重新计算所有epoch的选择键并比对best.pth）。best.onnx与epoch3导出及metrics model_sha一致，PyTorch严格载入best并以真实随机64×96输入核对12项ORT输出，rtol1e-3/atol1e-5通过。此轻量检查没有训练更新。

## Status 残留原因及修复

Engine.update每步写RUNNING；训练结束写complete.json后未重写status.json。因此RUNNING/locked=False是最后一次更新快照残留，不等于未完成，也不等于仍在训练。PowerShell正式查询入口与train_f5.py Status现在调用独立status_f5.py，先只读校验complete、所有artifact SHA及最终checkpoint/metrics，成功显示COMPLETED；无完成凭证且RUNNING/未锁显示INTERRUPTED；坏完成文件显示CORRUPT_COMPLETION。历史status.json和训练日志不重写。

train_f5.py仅main中的Status展示分支改变；修复前源码已复制到final_analysis/training_source_snapshot.py并核对其SHA等于训练identity中的旧源码SHA，所有非main AST定义完全相同（status_source_change.json）。完成凭证仍按其保存的历史identity核验，不伪造或更新旧训练身份。此查询修复使旧训练启动gate的源码hash失配，是预期的拒绝保护；F5已结束，不应再次Train/Resume训练。最终Val入口独立，不受影响。直接读取历史status.json仍看到RUNNING。

## 统一dev评价（DERIVED from MEASURED cache）

三模型都使用相同1187 ID、10748有效GT、相同sqrt(cls×obj)、native原图补32、ORT CPU FP32单线程、floor .001、NMS .3两次、IoU≥.5分数排序一对一及ignore中性。独立汇总逐图TP/FP与总体缓存一致。B_F4在六次评价中的逐图结果完全相同，仅计时有正常波动。小脸是原图sqrt(area)<32，重遮挡occlusion=2；忽略框不进分母。

|模型|同阈值|Overall R|Small R|Heavy R|FP/image|每图FP P95|
|---|---:|---:|---:|---:|---:|---:|
|B_F4|0.001|0.848251|0.774527|0.670376|2454.5080|4752.3|
|B_F4|0.1|0.824619|0.745425|0.615792|27.5746|104.9|
|B_F4|0.3|0.790845|0.697570|0.549550|4.9023|19.0|
|B_F4|0.5|0.745813|0.635614|0.456810|1.5375|7.0|
|B_F4|0.65|0.691291|0.560006|0.364070|0.6386|3.0|
|F5_control_geometry|0.001|0.838668|0.762976|0.653418|2479.0649|4710.3|
|F5_control_geometry|0.1|0.812616|0.733273|0.597774|23.9646|91.4|
|F5_control_geometry|0.3|0.774749|0.680318|0.529942|4.7380|18.0|
|F5_control_geometry|0.5|0.732043|0.621812|0.443031|1.6529|7.0|
|F5_control_geometry|0.65|0.685151|0.556256|0.356651|0.7380|3.0|
|F5_scale_geometry|0.001|0.834109|0.756826|0.645999|2288.5973|4395.7|
|F5_scale_geometry|0.1|0.806383|0.722922|0.589295|23.1938|81.1|
|F5_scale_geometry|0.3|0.765538|0.665617|0.509274|4.4195|17.0|
|F5_scale_geometry|0.5|0.720878|0.604860|0.421304|1.5088|7.0|
|F5_scale_geometry|0.65|0.670357|0.534953|0.334923|0.6470|3.0|

同阈值受分数校准影响，因此另看同FP预算上界下的实测网格最优点：每格为Recall / 实际FP/image。

|FP预算|B_F4|Control|Scale|
|---|---|---|---|
|0.1|无可行网格点|无可行网格点|无可行网格点|
|1|0.691291 / 0.639|0.685151 / 0.738|0.670357 / 0.647|
|5|0.790845 / 4.902|0.774749 / 4.738|0.765538 / 4.420|
|10|0.807499 / 9.862|0.793822 / 9.087|0.785914 / 8.614|
|50|0.824619 / 27.575|0.812616 / 23.965|0.806383 / 23.194|
|100|0.835783 / 65.430|0.823781 / 55.973|0.818571 / 55.592|
|500|0.846018 / 348.585|0.834946 / 326.394|0.831690 / 329.134|

这是同预算上界的比较，实际FP仍不同；只有12个固定阈值的逐图缓存，不能伪造精确等FP点或将曲线线性插值当作实测。未为细化阈值重新跑全量dev推理。完整各尺寸Recall见dev_comparison.json/CSV（tiny、10–32、32–96、96+）。AP始终标为score≥.001截断AP，不作为选优依据。

![Train loss](assets/bfa6f2d8_train_loss.png)
![Dev loss](assets/89b82816_dev_loss.png)
![Recall FP](assets/ff4663cc_overall_recall_fp.png)
![Small Recall FP](assets/b8e2d673_small_recall_fp.png)
![Heavy Recall FP](assets/deafea60_heavy_recall_fp.png)

## 定位候选覆盖与耗时

覆盖率是至少一个IoU≥.5候选存在的GT比例，允许同框覆盖多个GT；Recall仍为一对一。缓存只保留floor .001的阶段覆盖计数，无法推导0.65工作点的覆盖率，以下不能冒充该工作点指标。

|模型|阶段（floor .001）|GT覆盖率|一对一Recall|候选数|
|---|---|---:|---:|---:|
|B_F4|pre_nms|0.911798|0.911798|8309505|
|B_F4|local_nms|0.848902|0.848530|2948080|
|B_F4|global_nms|0.848623|0.848251|2922625|
|F5_control_geometry|pre_nms|0.908262|0.908262|9292980|
|F5_control_geometry|local_nms|0.839133|0.838761|2976436|
|F5_control_geometry|global_nms|0.839040|0.838668|2951671|
|F5_scale_geometry|pre_nms|0.907983|0.907983|8543019|
|F5_scale_geometry|local_nms|0.834667|0.834202|2752195|
|F5_scale_geometry|global_nms|0.834574|0.834109|2725536|

|模型|dev median ms|dev P95 ms|
|---|---:|---:|
|F5_control_geometry|556.07|1479.08|
|F5_scale_geometry|542.86|1410.17|
|B_F4|527.33|1397.44|

计时为既有.001低阈值native解码/NMS路径的真实计时，非直接0.65工作点部署测速；各组顺序运行且负载/温度未隔离，不把差异解释成结构加速。没有完整每图耗时可重算均值，保留原median/P95，不编造mean。

## 是否有实际收益

Scale在FP/image≤1的dev工作点及既定FP预算向量均未超过Control；因此**没有证据表明尺度增强带来了区别于普通微调的实际检测收益**。监督预检的小脸匹配/正样本位置增加，是训练可达性证据，不能替代本次模型Recall结果。普通微调在极低阈值可能有局部收益，但人工审核负担及B_F4工作点更重要，不能以海量FP下最大Recall选交付模型。保留两个F5模型供复核，不覆盖较优B_F4，不追加训练或新实验。

固定0.65、6事件配对bootstrap 2000次，Scale−Control总体Recall的95%百分位区间=[-0.023491634274125373, -0.004607852548718427]，Control−B_F4=[-0.010271774020971569, -0.0021291009387399695]。该区间不重新选阈值，只有六事件且checkpoint/阈值已使用同dev选择，不能作为独立泛化或多训练种子显著性证明。

## 冻结最终候选

以平均FP/image≤1为可审核的研究默认预算，在已有固定网格中最大化dev Recall，再按small/heavy Recall和FP并列判定；没有在Val上搜索。此预算沿用项目既有人工复核负担尺度，并非隐私安全保证。三者比较：

|模型|阈值|Overall R|Small R|Heavy R|FP/image|
|---|---:|---:|---:|---:|---:|
|F5_control_geometry|0.65|0.685151|0.556256|0.356651|0.7380|
|F5_scale_geometry|0.65|0.670357|0.534953|0.334923|0.6470|
|B_F4|0.65|0.691291|0.560006|0.364070|0.6386|

最终冻结B_F4、native、0.65，SHA `4e108f67666a3af5bdc4b7e5bf44e18f19b030a5f4b4f988d0ea996413481a4c`。dev FP中位0、P95=3、P99=10、max=32；均值预算不能保证所有图负担低，密集尾部仍需人工复核。dev召回约69%，仍存在明显漏检，不能自动视为隐私保护完整。生产模型/阈值暂不改。

## 成功与失败案例

在相同0.5阈值下，按Scale−Control TP差的最大/最小图选择两个dev案例，再仅对这2图×3模型做定向可视化（总6图推理）。绿色GT、红色预测，颜色本身不区分TP/FP；计数来自匹配，见case_metrics.json。不是总体抽样，也未重新用案例调参。

成功差异案例（历史证据位置：`../experiments/face_detection/f5_v2/final_analysis/case_0_F5_scale_geometry.jpg`，未纳入公开包）
失败差异案例（历史证据位置：`../experiments/face_detection/f5_v2/final_analysis/case_1_F5_scale_geometry.jpg`，未纳入公开包）
其余两模型同图对照保留在同目录case_0/1_B_F4、case_0/1_F5_control_geometry.jpg。

## WIDER Val 最终确认准备（待执行）

冻结计划在final_analysis/frozen_candidate.json。只确认最终B_F4@0.65，不重新比较/挑选F5，不在Val调整阈值。已有B_F4_floor001.sqlite完整3226图、相同模型SHA、同manifest/协议且无top-K；runner核验完整缓存SHA、ID覆盖后只读导入0.65框，复用真实预测，无需重新全量推理。旧.01缓存不用于低阈值尾部AP；本确认不宣称完整AP。原缓存和历史结果永不覆盖。

最终报告会输出固定工作点Recall/Small/Heavy/各尺寸、FP/image及分布、IoU覆盖率。缓存读入墙钟单独计，inference_seconds=0；历史推理耗时参考dev/已有历史日志，不把读取SQLite当作模型推理加速。

项目根目录手动执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\experiments\face_detection\f5_v2\final_analysis\final_val.ps1 -Mode Check
powershell -ExecutionPolicy Bypass -File .\experiments\face_detection\f5_v2\final_analysis\final_val.ps1 -Mode Run
powershell -ExecutionPolicy Bypass -File .\experiments\face_detection\f5_v2\final_analysis\final_val.ps1 -Mode Status
# 另一终端安全停止，完成当前图片提交后退出
powershell -ExecutionPolicy Bypass -File .\experiments\face_detection\f5_v2\final_analysis\final_val.ps1 -Mode Stop
powershell -ExecutionPolicy Bypass -File .\experiments\face_detection\f5_v2\final_analysis\final_val.ps1 -Mode Resume
# 修复后的训练状态查询
powershell -ExecutionPolicy Bypass -File .\experiments\face_detection\f5_v2\run.ps1 -Mode Status
```

规划耗时约1–5分钟（DERIVED/INFERRED：736MB历史JSON/SQLite读取、3226次轻量匹配及提交；未执行全量确认测量），磁盘/杀毒可能影响。新结果写final_analysis/wider_val_confirmation，逐图事务提交，进程锁防重复；Resume校验冻结计划/模型/manifest/源缓存/代码SHA并跳过已提交ID，异常保留数据库和failure记录，完成后metrics.json/complete.json。冻结输入变化拒绝混跑。Check执行固定匹配/重复框及SQLite重启去重小测试；本轮没有调用Run或Resume，最终Val结论仍是待执行任务。

## 局限与交付边界

一训练种子、三轮有限预算，dev来自6个Train事件且官方预训练可能已见过，非独立测试。工作点及checkpoint同dev选择有偏差，Val之前也做过项目诊断，不称盲测。12点网格不能精确对齐FP；未保存原预测框的dev缓存无法重算任意新阈值覆盖；所有缺口明确保留。历史训练文件before/after哈希相同，状态修复只修改查询入口。最终候选是研究交付准备，尚未替换生产模型。
