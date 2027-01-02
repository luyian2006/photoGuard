# F5 小脸监督链路与根因

本轮只使用冻结fit的相同96图、原始标注及epoch0/1/2种子。没有Val拟合、没有正式训练。本轮科学范围是初始化模型上的监督可达性，不是检测Recall提升。

## 1,447 的精确定义

旧代码先对每个视图的 assign_result.gt_inds>0 做unique，再映射到原始small GT，最后跨96×3个视图相加。因此1447是 **GT-视图匹配曝光数**，不是跨数据集去重的GT，也不是正样本位置数。原始小脸共487个，3次曝光共1461。旧真实小脸正样本位置数为4448，而非1447。

每个GT在同一视图最多记一次matched，跨epoch出现属于真实不同输入曝光；每个prior位置只记一次positive_assignment。原始small定义固定sqrt(raw w×h)<32，不随增强跨bin而改变。

## 为什么旧V2与Control完全相同

实际执行 [old_v2_pixel_identity.json](final_preflight/old_v2_pixel_identity.json)：造成全部14次未匹配的两张密集图，在三个epoch下旧V2和Control的最终输入tensor与bbox逐位相等。Group图三轮均落入full；Demonstration图一轮full、两轮因全GT union×1.2及方形窗口过大而fallback。其余目标已经获得匹配，不能靠只保住标签数突破天花板。

实际拦截原SimOTA dynamic_k_matching 的预选位置及冲突后winner，14次均已预选候选，但所有位置都被其他GT竞争获得，见 [matching_conflicts.json](final_preflight/matching_conflicts.json)。不是最小尺寸过滤、ignore误删或隐藏的第二次Resize。Data返回640 tensor，loss只stack→cuda→model，没有再resize抵消增强。

## 修复

保留原始GT、ignore及负例，不改matcher、loss权重或模型。Scale改成全GT包含的矩形上下文窗口；按实际round后的sx/sy同步变换全部框和ignore；只做一次最终resize；在letterbox余量允许时短轴最多伸展1.25倍。原小脸优先确定目标尺度16–32px，窗口仍受全GT包含下界约束。样本按hash相位+epoch的[full,target,random,target]轮换，防止同图三轮全full。每图曝光、两组顺序和更新数完全相同，无新增视图/标签。

这是预定主变量“尺度感知几何”的修订，包含最多1.25的纵横比扰动风险；并非恢复额外传感器细节。Control路径未变。设计与标准均在最终数据测量前写入 geometry_design.json、acceptance_plan.json，保留旧源码和数字。

## 监督指标、公式与分母

令v为一个图像-epoch视图、S_v为原始small GT集合、R_v为保留GT、A_v(p)为原SimOTA把prior p分配到的GT。

|指标|公式/单位|分母及范围|
|---|---|---|
|GT exposure|Σ_v card(S_v)，GT-视图次数|96图×3种子，1461|
|valid exposure|Σ_v card(S_v∩R_v)，GT-视图次数|同一1461分母，不按增强后<32重定义|
|matched exposure（旧指标）|Σ_v card({g∈S_v:∃p,A_v(p)=g})，每视图去重GT|1461，旧1447，本次1452|
|positive assignment|Σ_vΣ_p 1[A_v(p)∈S_v]，唯一prior-视图位置数|不将同GT的多个prior计成更多GT|
|unmatched rate|(valid−matched)/valid|1461，忽略框不计分母|
|cls contribution|Σ_small BCEWithLogits(cls, matched-IoU target)/max(all positive priors,1)|原loss归一化和权重1，跨视图总和|
|bbox contribution|5×Σ_small 原eiou_loss(decoded box,GT)/max(all positive priors,1)|原loss归一化和权重5，跨视图总和|
|gradient evidence|分别求small cls、bbox项对模型参数的L2梯度范数|2张含小脸真实图×两臂；非零、有限|

分类/定位项分解总和与原criterion相应项实际assert_close，不改变训练返回loss。loss值变大并不自动表示监督更好，定位loss下降也不会被当作监督减少。没有以新正样本数替换或删除旧1447检查。

## 实际结果（MEASURED/DERIVED）

|指标|Control|Scale|
|---|---:|---:|
|valid|2460|2460|
|matched|2446|2451|
|small_exposure|1461|1461|
|small_valid|1461|1461|
|small_matched|1447|1452|
|small_positive_priors|4448|4933|
|small_unmatched_rate|0.009582477754962349|0.006160164271047264|
|heavy_matched|436|439|
|small_cls_loss|31.313288068398833|31.51654588803649|
|small_bbox_loss|76.57813485711813|72.62368351221085|

三epoch small matched：Control={'0': {'matched': 815, 'small_matched': 482, 'heavy_matched': 145, 'small_positive_priors': 1475}, '1': {'matched': 815, 'small_matched': 482, 'heavy_matched': 145, 'small_positive_priors': 1492}, '2': {'matched': 816, 'small_matched': 483, 'heavy_matched': 146, 'small_positive_priors': 1481}}；Scale={'0': {'matched': 817, 'small_matched': 484, 'heavy_matched': 147, 'small_positive_priors': 1668}, '1': {'matched': 816, 'small_matched': 483, 'heavy_matched': 145, 'small_positive_priors': 1616}, '2': {'matched': 818, 'small_matched': 485, 'heavy_matched': 147, 'small_positive_priors': 1649}}。净增5次，三个epoch分别+2/+1/+2；原检查严格大于1447仍保留。冻结标准另要求至少2次净增、至少2个epoch改善、总体/重遮挡不降低、所有2460有效GT保留，以及改变视图small sqrt-area成对倍率中位≥1.10；本次为1.118296。

小脸stride8/16/32正样本：Control={'8': 3557, '16': 764, '32': 127}；Scale={'8': 4031, '16': 798, '32': 104}。像素width/height/area的min/P10/median/P90/max见supervision_summary.json。GT级原索引、分配prior ID、stride、IoU和loss均在supervision_per_gt.csv，未过滤和未复制框。

新增匹配10、失去匹配5、净增5，具体ID在gt_transition_audit.json。分配IoU质量及跨epoch全局去重数：`{"F5_control_geometry": {"positive_priors": 4448, "zero_iou": 5, "iou_quantiles": [0.0, 0.3641699552536011, 0.7192146182060242, 0.8649087190628052, 0.9703035950660706], "global_unique_small_gt": 487, "global_unique_matched_small_gt": 486}, "F5_scale_geometry": {"positive_priors": 4933, "zero_iou": 3, "iou_quantiles": [0.0, 0.41387905478477477, 0.7120012640953064, 0.8591968894004822, 0.9736144542694092], "global_unique_small_gt": 487, "global_unique_matched_small_gt": 486}}`。匹配器和代价未改，也没有强制填充正例；训练匹配IoU不应冒充评价IoU≥.5的检测成功。

单项梯度证据：`{"status": "PASS", "records": [{"id": "wider_train:34--Baseball/34_Baseball_Baseball_34_67.jpg", "arm": "F5_control_geometry", "assigned_small_priors": 5, "cls_loss": 0.29652827978134155, "cls_gradient_norm": 1.1178260025798188, "bbox_loss": 0.79039466381073, "bbox_gradient_norm": 19.938865273559678}, {"id": "wider_train:34--Baseball/34_Baseball_Baseball_34_67.jpg", "arm": "F5_scale_geometry", "assigned_small_priors": 6, "cls_loss": 0.2990013659000397, "cls_gradient_norm": 1.2332254387017705, "bbox_loss": 0.726850688457489, "bbox_gradient_norm": 30.22266622883807}, {"id": "wider_train:44--Aerobics/44_Aerobics_Aerobics_44_62.jpg", "arm": "F5_control_geometry", "assigned_small_priors": 23, "cls_loss": 0.25636544823646545, "cls_gradient_norm": 0.31755487087731227, "bbox_loss": 0.5193524956703186, "bbox_gradient_norm": 9.971436582140035}, {"id": "wider_train:44--Aerobics/44_Aerobics_Aerobics_44_62.jpg", "arm": "F5_scale_geometry", "assigned_small_priors": 24, "cls_loss": 0.2625180184841156, "cls_gradient_norm": 0.3341173432058501, "bbox_loss": 0.5549519062042236, "bbox_gradient_norm": 7.802665597377882}]}`。主训练loss还含objectness及缺失关键点屏蔽，真实GPU更新由同一Engine执行，已重新做停止、异常及跨进程恢复。确定性使同输入输出逐位一致；三epoch配对检查用于避免单次随机翻转决定结论，不声称多种子泛化显著性。
