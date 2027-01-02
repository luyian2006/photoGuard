# 数据、正式算法与独立性证据

本轮仅准备与轻量验收；未训练、未微调、未修改原算法/权重/原数据/历史结果，未提交或推送GitHub。完整测试仅由用户手动启动。

## 许可与引用

UFDD来自作者的 [官方项目](https://ufdd.info/)、[站点仓库](https://github.com/hadgend/UFDD/tree/gh-pages)及其链接的 [官方数据目录](https://drive.google.com/drive/folders/13HMDDhq-hglX3k6UdIU967_e75k68Lk1)。本地包为UFDD-V1-05042018，README更新2018-05-11。已阅读项目原有官方README快照 `../../docs/dataset_audit_evidence/ufdd_readme.txt`、图片来源表与许可审计。2026-12-31再次访问项目站点未成功，不能将访问失败解释为条款变更。

README只明确标注供学术用途；图片仍按 `image_source.json` 中各作者条款使用，发布者不保证每图许可正确并要求使用者逐图核实。先前逐图审计记录4644张缺有效URL、1780张仍缺原图许可证据；这些不是已取得统一授权的图片。没有发现明确禁止当前非商业课程本地评价的条款，但这不构成逐图权利已确认的法律结论。依本次用户要求如实记录，继续技术准备，不新增许可批准门禁。图片、转换后标注、叠图和案例均只留本地，不公开再分发原始数据。需要再分发时须回到各图片许可，不能仅凭学术标注授权统一再许可。

引用：Nada, H.; Sindagi, V. A.; Zhang, H.; Patel, V. M. *Pushing the Limits of Unconstrained Face Detection: a Challenge Dataset and Baseline Results*. BTAS 2018，[作者论文](https://arxiv.org/abs/1804.10275)。论文描述数量与发行包存在历史差异；本实验按实际发行文件统计。

BoofCV来自 [作者官方QR基准](https://boofcv.org/index.php?title=Performance:QrCode)链接的 `qrcodes_v3.zip`。网页公开提供测试图片和评测代码，并给出引用格式；已阅读项目历史下载清单、ZIP与来源快照。包内没有找到明确覆盖该独立regression ZIP的LICENSE。BoofCV库的Apache 2.0、网页页脚的文本许可、其他仓库的许可均不能直接等同图片包许可。没有发现明确禁止本次非商业课程本地评价的条款；单独数据包许可和再分发权仍未确认。按用户要求继续本地技术准备，不公开上传数据，不宣称已明确授权。

采用官方指定引用：Peter Abeles. *Study of QR Code Scanning Performance in Different Environments. V3*, 2019-03-19，[官方引用与类别说明](https://boofcv.org/index.php?title=Performance:QrCode)。代码的开源许可、模型许可、数据图片许可分别记录；本轮不发布任何材料。

## 独立性：历史准备报告不能替代后续使用审计

12月8日准备报告确实把UFDD和BoofCV留作测试候选，早期WIDER/F7/ZVZ实验也未使用它们。但本次查到后来的直接证据：

- `../../../evaluation_20261228/report/images.csv`：400张UFDD（294正图、106负图）和500张BoofCV已用于12月28日测评；原图来源ID可逐一对应当前发行包。UFDD当时使用384×384缩放填边版本，不能仅靠文件哈希发现其与原分辨率图片的关联。
- `../../../evaluation_20261228/cases.json` 与 `README.txt`：30张精选问题图及逐图反馈。
- `../../../PhotoGuard_A_github_delivery_20261217/A/docs/CHALLENGE_REPAIR_20261228.md`：明确记载用这些问题图进行开发、前后复跑和算法修复。13张人脸、13张QR及4张文字负图参与后处理优化。
- 官方main的相应说明：[CHALLENGE_REPAIR_20261228.md](https://github.com/luyian2006/photoGuard/blob/0c6fff8c27e717644f6af31d94caf9843cfc7fbf/A/docs/CHALLENGE_REPAIR_20261228.md)。

所以两库不能整体描述为“未见独立测试集”。本轮保守排除完整的400/500张已评测图片，而不只排除30张精选问题图；同时排除确认的同场景/同一码图变体。排除依据是历史使用和来源关系，不是本轮检测效果。`audit/historical_exposure.json`记录900个源ID及旧评测图片SHA256；`review_decisions.json`绑定本次复核对象SHA256，接触表在 `audit/exposure_review_*.jpg`。剩余部分最多属于“排除已知暴露后的同域留出”，域级开发偏差仍需披露。

训练侧：核对WIDER Train/Val共16106个原文件，包括历史被排除的训练图片；内部dev的1187个ID全部属于这些已核对文件。重新核对文件SHA256、EXIF规范化像素SHA256与64位pHash，检索汉明距离≤7，并沿用已有逐对视觉证据。已确认 `ufdd:rain/rain_03204.jpg` 与 `wider_train:21--Festival/21_Festival_Festival_21_41.jpg` 同场景；即使训练清单曾隔离该WIDER文件，本轮仍在测试侧排除UFDD对应图。

QR训练来源以实际 `runs/zvz_v8n_01/args.yaml`、`runs/zvz_v8n_hardneg_v2/args.yaml`、V2 snapshot.json及实际落盘训练/验证文件为依据。核对ZVZ原始921图和两轮共1861个物化输入文件（含重复加权），与BoofCV未检出文件/像素精确重复或pHash≤7候选。下载过但未进入这些训练来源的AnTruong v7，不认定为训练数据。历史缓存回归使用WIDER dev和ZVZ；后续挑战回归使用上述外部库问题图，已单独排除。

pHash检索不能证明没有大幅裁剪、旋转、换视角或未记录的数据使用。BoofCV旋转、曝光、同码和同物体系列还要按来源复核，不能仅凭“哈希不同”认定独立采集。所有排除是清单排除，不删除原文件。

本次完整复核73对历史暴露近邻，另对剩余20张BoofCV逐一查看原类别相邻采集及旋转pHash近邻。再确认18张属于相同物体、码图和拍摄设置的系列（见`source_exclusions.json`与`audit/adjacent_review_*.jpg`），只剩`blurred/image008.jpg`和`nominal/image024.jpg`，每张1个标注QR。前一次按接触表估计3个目标不作为数量依据，最终重新解析原始标注为2个。没有为了满足原536张目标而保留已暴露图片。两张不足以支持广泛的二维码泛化论断，只能如实报告这两个未检出已知重复的留出文件。

此外对已知C反馈原始输入缩略图、5张场景预览、旧示例/夹具和本地test_real，共96个现有输入文件重新计算哈希和pHash，与两库候选交叉检索，候选0对；详见`audit/legacy_input_overlap.json`。这些输入曾用于回归开发，不把它们自动视为训练数据。此检查不覆盖未提供的C原始大图，也不保证被裁剪/拼接后的局部重叠都能查出。

最终冻结：UFDD排除402个唯一源图后剩6022，按场景比例抽取1000张，1553脸，445正图、555负图、683个面积<32²的小脸。BoofCV排除534个唯一检测源图，冻结2张/2目标。原始536图有168张多码，最终两图均单码；不能把原库多码统计当作当前冻结集的多码分母。所有场景数量均在`audit/summary.json`和冻结清单中保存。

预训练来源单列：YuNet/F4沿用官方WIDER来源，SCRFD官方公开 [WIDER训练说明](https://github.com/deepinsight/insightface/tree/master/detection/scrfd)，QR V1初始化为官方YOLOv8n，公开 [COCO预训练说明](https://docs.ultralytics.com/models/yolov8/)。本地F4是历史保留的官方初始化/导出方案，不在本轮再训练。没有取得各上游checkpoint完整逐图训练名单，不能证明上游预训练未接触UFDD/BoofCV。项目已知使用记录的排除不消除这项未知性。

## 质量与坐标

UFDD实际6424张、10895脸、3450张合法空标注干扰负图。按官方TXT重新核对全部逐行数据，既有TXT/MAT交叉核对一致。前四列xywh转半开xyxy，后五个零语义未知，不解释成无遮挡/清晰；没有已知可用ignore属性，不虚构困难属性。场景按原目录rain、snow、haze、focus、motion、illumination、lens、distractor。

BoofCV实际562张，其中536张检测图、1232个QR四边形；26张纯解码图没有定位真值，排除。原标注逐文件重新解析并与已有转换核对，检查有限数值、四角、凸性、正面积及图像相交。该QR基准的定位对象为QR Code；未把ZVZ的DataMatrix、Aztec或PDF417混入真值。536张均有QR，无完整QR负图；负图误报率为N/A。

BoofCV有84张非默认EXIF方向。正式接口按EXIF校正读图，本测试同时变换原角点；四角按像素中心使用w−1/h−1进行八种方向变换，再求包围框；人脸坐标均为方向1。预检用非对称像素标记逐一核对八种变换和Pillow一致。实际图片、预测框、GT和Mask始终在同一校正后原分辨率坐标系。原文件保持不变。

检测使用最终交付给用户、人工确认前的bbox；QR默认没有可靠公开corners，保留矩形降级，不伪造预测四角。覆盖评价真值使用原QR四边形，人脸用原标注矩形；正式候选全选、build_mask(expand=4)。不以补偿前框取代最终框抬高IoU。

## 冻结正式算法

固定main提交 `0c6fff8c27e717644f6af31d94caf9843cfc7fbf`。`github_tree.json`来自GitHub当前main树；16个算法/模型清单文件按上游Git blob校验。仓库有混合LF/CRLF，快照逐字节符合Git blob；只是展示工具换行时才恢复该文件上游换行。`github_verification.json`保存本地各版本对比。测试从 `frozen_runtime` 导入，原正式目录不修改。

人脸：F4_dynamic.onnx + scrfd_10g.onnx；候选A≥0.50、B≥0.30、NMS 0.30、SCRFD输入1280，四方向；保留正式限尺寸视图、来源特定可靠性筛选、≤800px输入的小脸2×/3×有界采样、gamma救援、小脸框修正和geometry-union-v4候选合并。筛选存在分支阈值，完整源代码为准；不是历史F7并集即可代替。

QR：qr_v2.pt；YOLO原始floor=0.001、候选筛选0.025、imgsz=640、IoU NMS=0.70、max_det=300、classes=[0]、FP32。保留正式四方向、CLAHE、局部裁剪、投影finder/结构候选、qr-text-evidence-v2、geometry-union-v4，以及合并后的边界补偿。0.025来自本次所核对的正式代码，不是根据本次独立集选阈值；0.25历史工作点不用于替换。

|模型|SHA256|
|---|---|
|F4_dynamic.onnx|4e108f67666a3af5bdc4b7e5bf44e18f19b030a5f4b4f988d0ea996413481a4c|
|scrfd_10g.onnx|5838f7fe053675b1c7a08b633df49e7af5495cee0493c7dcf6697200b85b5b91|
|qr_v2.pt|0e5d6947ffb759b5a4a82472779cd3f8cf8bfbb450e1cf4956af6d53829803d4|

正式代码显式采用ONNX CPUExecutionProvider和Ultralytics device=cpu；当前交付环境torch为CPU构建。为保持正式算法一致，本轮不替换GPU后端，不修改设备硬编码，也不安装/升级环境。预热和模型加载不计入检测时间。已知动态ONNX输出形状元数据警告只关闭warning日志，保留error与异常；模型输出张量检查仍由原正式代码执行。

完整参数、名单与模型哈希以 `frozen/config.json`、`frozen/lock.json`为准。运行时逐一校验，修改后拒绝将新结果混入原断点。报告严格区分历史开发/验证、12月28日反馈开发和此次最终留出评价，跨数据与版本变化不归因为某项优化的因果收益。
