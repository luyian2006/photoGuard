# PhotoGuard_A 数据准备与验收（人脸与二维码）

更新时间：2026-12-08T09:54:34+08:00（上海）。

**验收状态：尚未无条件通过。** 图片获取/处理结果以本报告下表为准；UFDD逐图许可未全部核实，已对20对检索结果完成接触表视觉复核；此复核不证明检索阈值以外没有同场景图片。未训练、未修改正式算法、未覆盖YuNet、未获取BarBeR或WIDER Test。

## 1. 数据获取与磁盘

下载前C盘剩余约63.9 GiB；人脸原始图片保存在ZIP中，不解压、不生成processed图片副本；二维码见后续实际验收章节。已有标注与证据直接复用。

|数据|指定用途|下载状态|已传输/总字节|完整性|
|---|---|---|---:|---|
|wider_train|train|verified|1,465,602,149/1,465,602,149|passed; SHA256=e23b76129c825cafae8be944f65310b2e1ba1c76885afe732f179c41e5ed6d59|
|wider_val|val|verified|362,752,168/362,752,168|passed; SHA256=f9efbd09f28c5d2d884be8c0eaef3967158c866a593fc36ab0413e4b2a58a17a|
|ufdd|test|verified|654,137,488/654,137,488|passed; SHA256=828d736c3fd67d88f12c6489eca16ecbae3826439ed1caec91a38dcc75338899|

当前datasets逻辑文件大小：4,043,802,275字节（分段文件可能含尚未写入的空洞，不能作为实际下载量）。磁盘剩余：61,726,404,608字节。

来源：WIDER Train/Val使用[官方页面链接的HF镜像](https://huggingface.co/datasets/wider_face/tree/main/data)，官方LFS SHA256分别为`e23b76129c825cafae8be944f65310b2e1ba1c76885afe732f179c41e5ed6d59`、`f9efbd09f28c5d2d884be8c0eaef3967158c866a593fc36ab0413e4b2a58a17a`。UFDD来自[官方Google Drive](https://drive.google.com/drive/folders/13HMDDhq-hglX3k6UdIU967_e75k68Lk1)，UFDD-V1-05042018，README更新2018-05-11；无上游公开SHA256，本次固定本地哈希并验ZIP CRC。具体URL、断点及失败日志见`datasets/manifests/*download.json`与`*ranges.json`。

## 2. 图片、标注和清洗数量

|数据|标注图数|ZIP图片数|可读取图|保留图|隔离图|原始框|保留有效框|ignore框|裁边框|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|wider_train|12880|12880|12880|12876|4|159420|156909|2426|1|
|wider_val|3226|3226|3226|3226|0|39708|39112|596|1|
|ufdd|6424|6424|6424|6424|0|10895|10895|0|0|

数量定义：原始框包含invalid和零尺寸框；有效框排除ignore且只计included图。ignore行不删除，原始值/行号/属性均保留。裁边仅生成派生坐标，不改原框；非正宽高、无可见面积与source invalid分别标记。零框图片按官方记录保留，不把缺失标签当负例。

1. wider_train 隔离原因（可重叠）：`{"cross_split_duplicate_or_near_candidate": 2, "within_split_exact_duplicate": 2}`；无标注ZIP成员数：0；最终合法负例数：4。
1. wider_val 隔离原因（可重叠）：`{}`；无标注ZIP成员数：0；最终合法负例数：0。
1. ufdd 隔离原因（可重叠）：`{}`；无标注ZIP成员数：0；最终合法负例数：3450。

## 3. 数据分布

统计按原始存储图像尺寸；困难属性来自官方标签，不以模糊分数删除难例。UFDD的5个尾部零字段不解释为清晰/无遮挡。

### wider_train

宽度分位数：`{'min': 1024.0, 'p10': 1024.0, 'p50': 1024.0, 'p90': 1024.0, 'max': 1024.0}`；高度：`{'min': 171.0, 'p10': 579.0, 'p50': 760.0, 'p90': 1515.1000000000004, 'max': 9108.0}`。
人脸√面积分位数（有效几何框）：`{'min': 1.4142135623730951, 'p10': 7.3484692283495345, 'p50': 17.88854381999832, 'p90': 66.40783086353596, 'max': 1047.348557071618}`。
属性计数：`{"blur": {"0.0": 21344, "2.0": 94850, "1.0": 40800}, "occlusion": {"0.0": 94128, "2.0": 35268, "1.0": 27598}, "pose": {"0.0": 151003, "1.0": 5991}}`。

### wider_val

宽度分位数：`{'min': 1024.0, 'p10': 1024.0, 'p50': 1024.0, 'p90': 1024.0, 'max': 1024.0}`；高度：`{'min': 218.0, 'p10': 577.0, 'p50': 754.0, 'p90': 1528.5, 'max': 5541.0}`。
人脸√面积分位数（有效几何框）：`{'min': 2.0, 'p10': 7.0, 'p50': 17.88854381999832, 'p90': 67.76429738438966, 'max': 1110.761900678989}`。
属性计数：`{"blur": {"2.0": 23369, "0.0": 5365, "1.0": 10378}, "occlusion": {"2.0": 8587, "1.0": 7097, "0.0": 23428}, "pose": {"0.0": 37475, "1.0": 1637}}`。

### ufdd

宽度分位数：`{'min': 1024.0, 'p10': 1024.0, 'p50': 1024.0, 'p90': 1024.0, 'max': 1024.0}`；高度：`{'min': 279.0, 'p10': 577.0, 'p50': 683.0, 'p90': 1037.3999999999996, 'max': 2349.0}`。
人脸√面积分位数（有效几何框）：`{'min': 3.0, 'p10': 14.324711942226694, 'p50': 32.31098884280702, 'p90': 94.99473669630333, 'max': 1114.9264549736006}`。
属性计数：`{"blur": {"unknown": 10895}, "occlusion": {"unknown": 10895}, "pose": {"unknown": 10895}}`。

![图片分辨率、人脸尺寸及清洗数量](../datasets/manifests/distributions.png)

## 4. 重复与泄漏

实际近重复候选对数：17；多图关联组数：19。
精确重复使用原文件SHA256与EXIF规范化RGB像素SHA256；pHash≤7的候选全枚举，缩略图差异和相关系数附在清单中。候选全部保守分组，优先test>val>train，低优先级侧隔离；同集合近重复保留，训练/验证精确副本仅保留一份，UFDD原始名单冻结。
该方法不能证明不存在大幅裁剪、局部重复、换视角或同视频近似场景。没有可靠视频/拍摄会话标识的部分仍需人工检查。`duplicate_pairs.json`、`near_candidates.json`和`duplicate_groups.json`区分精确证据与候选，另见`face_visual_review.json`：20对精确/近重复检索结果均已视觉确认是相同图片或同场景变体；保留原候选文件便于追溯。

## 5. 来源和许可

WIDER遵循官方CC BY-NC-ND声明，限本次非商业课程研究；原始文件只读留存，不发布修改后图片。UFDD标注仅限学术用途；每图需遵循原作者许可，README不保证图片许可状态。
对全部UFDD图片完成来源元数据匹配：`{'no_valid_source_url': 4644, 'requires_original_license_evidence': 1780}`；原始来源记录数6441。逐图清单：`ufdd_source_license_inventory.jsonl`。无URL、搜索引擎结果、仅作者栏CC0/Unsplash文字均不能证明逐图许可。
本次未完成全部原始网页逐项授权验证；相关图片保持本地待核实状态，不称为已获统一商用或再分发许可。

## 6. 格式、最终划分与恢复

目录及格式见[datasets/README.md](../datasets/README.md)。每条记录包含archive/member、官方split、included、原始bbox/属性/行号、ignore原因、group_id、图像哈希、来源和许可状态；processed不包含图片副本。训练只允许wider_train，验证只允许wider_val，UFDD固定test。跨集合疑似重复优先保护UFDD，再保护val。
```powershell
python datasets/scripts/resume.py
```

建立`datasets/STOP`可安全停止；删除STOP后同命令恢复。断点文件保留，图片解码结果逐100张提交SQLite；重跑复用通过检查的图片。系统文件锁避免重复运行。关机后需重新运行恢复命令，不安装开机启动任务。大型raw/processed/manifests均已加入.gitignore。

## 7. 验收条件与尚未解决的问题

图片与标注处理已完成的数据集：wider_train, wider_val, ufdd；缺少完整图片包：[]。
1. 未完成的下载/图像解码/几何验收/全库近重复步骤必须完成后才能计入有效数据量。
2. UFDD逐图许可尚未全部核实；它仍是冻结的独立测试候选，不能宣布法律授权已全部验收。
3. 已完成20对检索结果视觉复核；尚不能排除阈值之外的同场景风险。UFDD精确坐标边界约定仍待原始评估代码确认。
4. 模型无关数据格式不替代训练器的ignore支持。训练器不得把ignore区域作为确定背景。
**人脸数据技术准备已完成。** WIDER训练/验证文件完整、清单一致、发现的跨集合重复已隔离；可进入训练适配阶段，训练器必须支持ignore。UFDD继续冻结为独立测试候选，其逐图许可和未检出的同场景风险使完整实验尚不能无条件验收。未启动训练。


<!-- QR_PREPARATION_START -->

# 二维码替代数据实际验收与最终结论

证据汇总时间：2026-12-08T09:54:27+08:00（上海）。`MEASURED`=本机完整文件计算；`SOURCE`=原发布说明；`UNVERIFIED`=尚无足够证据。

**结论：完成了实际获取、解压、完整性检查、标准化、重复检索及分组清单；二维码正式训练条件尚未满足。** ZVZ-real-512作为已验收的研究用小规模训练/验证候选，BoofCV v3冻结为外部测试候选（许可未核实，不放行正式使用）。QR Surfaces不进入定位训练。BarBeR按用户要求暂缓；Roboflow按用户回复暂不处理，没有索要或保存API key。

## 8. 下载、来源、版本和许可

|来源|完整下载实测|版本与许可|采用状态|
|---|---:|---|---|
|[BoofCV官方基准](https://boofcv.org/index.php?title=Performance:QrCode)|201,987,330字节，562张图|qrcodes_v3.zip；基准说明2019-03-19。包内未见适用本包的LICENSE|冻结测试候选，许可待核实|
|[ABBYY官方ZVZ](https://github.com/abbyy/barcode_detection_benchmark)|109,895,240字节，921张图|ZVZ-real-512；官方2022-08-20更新下载入口；包内LICENSE.txt含CC BY 4.0和仅供学术研究的前置声明|非商业课程研究用小规模候选，不据此放行商用|
|[QR Surfaces官方v1](https://data.mendeley.com/datasets/m6mfwc52vk/1)|384,232,282字节，960张图|2023-11-13，DOI 10.17632/m6mfwc52vk.1，CC BY 4.0|定位任务不采用|
|[Roboflow QR v1](https://universe.roboflow.com/lihang-xu/qr-code-oerhe/dataset/1)|未下载，实际验收0张|公开页面声明562张、CC BY 4.0；公开API需key、网页访问受限|用户已明确暂不处理|

BoofCV网站“自由获取”不等于明确数据许可；BoofCV库代码许可、BoofCV-Data仓库的CC BY说明均不能自动覆盖单独的regression ZIP。ZVZ代码仓库Apache-2.0也不能代替其压缩包内数据许可。本次保留原LICENSE，不擅自消除ZVZ前置声明与CC条款的解释空间。

引用：BoofCV使用Peter Abeles, *Study of QR Code Scanning Performance in Different Environments. V3* (2019)；ZVZ使用Zharkov等，*New Benchmarks for Barcode Detection Using Both Synthetic and Real Data*, DOI [10.1007/978-3-030-57058-3_34](https://doi.org/10.1007/978-3-030-57058-3_34)；Surfaces引用Benito-Altamirano、Martínez-Carpena及上述DOI。

|数据包|实际下载URL|SHA256|
|---|---|---|
|boofcv|[官方文件](https://boofcv.org/notwiki/regression/fiducial/qrcodes_v3.zip)|`a136c676448e9bafbe5c2fe9487728b0da3c823aeace6bc74d1c7fb2f86fe7be`|
|zvz|[官方文件](https://drive.usercontent.google.com/download?id=1rK_DpqvCLzqwIuu86L-ScrbtFnB-7HyX&export=download&confirm=t)|`2a25c6c22455621f89651a659b5715fe56b26cb1d4b30d07ac6dec51db971458`|
|surfaces|[官方文件](https://data.mendeley.com/public-files/datasets/m6mfwc52vk/files/67b47b85-0e10-4095-8c61-331de5039791/file_downloaded)|`706352654a744217b6853c77362f4a32cc318d941b715423948ba2108aae7523`|

三包均通过ZIP CRC及完整图片解码；Surfaces另匹配官方文件API公布的SHA256，另外两包的哈希是本次固定的本地版本指纹，不能冒称上游签名。下载源和断点分别保存在`*_download.json`、`*_ranges.json`；原始包及唯一解压副本设为只读。无失败分段计入成功数量。

所有datasets文件逻辑大小：4,043,802,275字节（3.77 GiB）；当前磁盘剩余61,726,470,144字节（57.49 GiB）。逻辑大小不等于NTFS实际分配簇大小。人脸保留ZIP不复制图片；二维码按请求解压一份，processed只保存引用。

## 9. 原始数量、清洗结果与真实性

|数据|可读图片|有QR定位标注的图片|原始/有效QR实例|定位可用图片（去精确重复）|合法QR负例|
|---|---:|---:|---:|---:|---:|
|BoofCV|562|536|1232 / 1232|536（许可候选）|0|
|ZVZ-real-512|921|137|147 / 147|920，含136张QR正例、146个QR实例|784|
|QR Surfaces|960|0个文件提供实拍定位真值|未知 / 0，不能解释为图片没有QR|0|0（缺标签不能当负例）|

BoofCV的562=536张检测图+26张纯解码图；26张没有定位四角，不伪造全图框。536中44张为同图/同场景旋转系列，28张brightness来自调整曝光的同场景；pathological 23张是人为构造的破坏性码，noncompliant 16张包含非标准码（也有实拍）。high_version等类别也有干净码图，故453张“实拍候选”不是已证实的独立实拍数。观察到多个类别共享夹板、包装及场景。**536表示不同文件，不表示536次独立采集；独立原始采集总数UNVERIFIED。** 所有BoofCV文件只处于测试域，不跨train/val。旋转类别仅据来源认定系列，不臆断44张全部是软件增强。

ZVZ-real-512是官方原图缩小版本，不是额外生成的921张独立增强图。库内1对精确相同像素：Special_0027.jpg与Special_0029.jpg，保留一份并保留排除记录；原始文件不删除。其余920个像素不同文件仍可能是同书封、同物品或连拍；来源混有实拍、扫描/文档图，不能全称实拍照片。全部18个条码类型保留，只有原Type严格等于`QRCode`的147个实例算QR；DataMatrix、Aztec、PDF417均不算。

QR Surfaces实际有92张flat/random标准images目录实拍候选（42+50）、8张flat根目录额外实拍图、819张synthetic_small图、41张bitmap码图，共960。flat/random的2张bitmap完全相同。911个图片JSON仅有id/id_original/deformation，41个码信息JSON为data/error_correction/id/version；没有真实照片的bbox或polygon。100张实拍候选的QR实例数没有真值可复算。synthetic_small附有部分YOLO资料不使实拍部分获得定位真值，本次不导入合成训练数据。

实际缺失/损坏检查：3包图片全部能解码；BoofCV 536份定位TXT与536图一一对应；ZVZ 921份XML与921图一一对应；孤立定位文件0，非有限/非四点/自交或退化QR四边形0，越界QR四角0。几何有效不代表每个角点都已逐实例人工确认准确；没有通过自动检测器生成替代真值。

## 10. 格式与任务兼容性

统一逐图JSONL保存id、dataset、path、image哈希/尺寸、source_group、group_id、official_split、split、included、release_allowed、sample_kind、原始标签文件、raw_index、polygon_xy、geometry_source、ignore及原因。人脸继续使用annotations/raw_bbox_xywh/attributes/raw_line，UFDD不参与二维码数据或训练。

BoofCV TXT支持SETS每行8数和每点一行两数两种格式；跳过注释后每8个浮点数组成一个原始四边形，保留原行号。ZVZ XML读取`Barcode Type`、`Polygon/Points/Point X,Y`及Value，保留原序；无标签的图不转负例。

原polygon不修改，bbox由polygon的min/max派生，并显式命名为bbox_xyxy_from_polygon / bbox_xyxy_clipped；不把bbox四顶点反向冒充真实角点。`qr_bbox_index.json`和`qr_polygon_index.json`分别提供任务视图。可支持bbox检测及几何四角回归；角点起始语义没有统一保证，后续须采用循环不变匹配或可追溯排序。四边形可光栅化为粗区域监督，但不是精确物体边界分割真值，曲面码尤其不能据此声称获得像素级mask。

坐标均在原始存储像素中；BoofCV有84张EXIF方向非1，ZVZ为0。当前不改图、不改原角点；下游必须禁用自动EXIF旋转，或同时严格变换图片和四角，禁止只旋转图片。抽样叠加检查使用存储像素，所见定位对应正常。

## 11. 分布与困难样本

|数据|宽度min / median / max|高度min / median / max|QR最短边min / median / max|<32px QR|多码图|
|---|---|---|---|---:|---:|
|boofcv|95.0 / 1437.0 / 4032.0|126.0 / 1348.5 / 4032.0|35.2 / 178.1 / 2717.2|0/1232|168|
|zvz|209.0 / 384.0 / 512.0|170.0 / 512.0 / 512.0|11.8 / 49.8 / 177.6|18/147|4|

上述尺寸统计按原始存储像素；BoofCV全图分辨率表包含26张解码图，检测子集的分位数另见qr_summary.json/split_counts/test_candidate。小码定义是四边形最短边<32像素，ZVZ为18/147=12.24%；若用√polygon面积<32则17/147。缩放到模型输入后比例会改变，不将原始分辨率结果当作训练输入结果。

|BoofCV检测类别|图数|占536检测图|
|---|---:|---:|
|blurred|45|8.40%|
|bright_spots|32|5.97%|
|brightness|28|5.22%|
|close|40|7.46%|
|curved|50|9.33%|
|damaged|37|6.90%|
|glare|50|9.33%|
|high_version|33|6.16%|
|lots|7|1.31%|
|monitor|17|3.17%|
|nominal|65|12.13%|
|noncompliant|16|2.99%|
|pathological|23|4.29%|
|perspective|35|6.53%|
|rotations|44|8.21%|
|shadows|14|2.61%|

类别反映发布者设定的困难场景，不是逐目标可叠加的模糊/遮挡标签。ZVZ没有可直接统计的blur/occlusion难度字段，实际比例UNVERIFIED，不用未校准图像清晰度分数冒充真值。保留模糊、倾斜、曲面、反光及合法非QR负例。

![二维码分布](../datasets/manifests/qr_distributions.png)

人脸补充统计（只计最终included有效框，避免与原始框统计混淆）：

|数据|有效框|√bbox面积<32|比例|
|---|---:|---:|---:|
|wider_train|156909|114814|73.17%|
|wider_val|39112|28179|72.05%|
|ufdd|10895|5390|49.47%|

WIDER模糊、遮挡和姿态属性及UFDD目录条件全频数见`face_final_statistics.json`；UFDD尾部5个零不解释成清晰/无遮挡。UFDD TXT/MAT独立复算通过：6,424张、10,895真实框、3,450负样本哨兵（-1四元组）单独识别、0不一致，见`ufdd_mat_txt_check.json`。

## 12. 重复、泄漏与人工复核

全部2443个二维码包图片执行文件SHA256、EXIF规范化RGB像素SHA256和64位pHash汉明距离≤7的全对检索，包括未采用的Surfaces。库内：BoofCV 354对近重复候选；ZVZ 131对候选+1对像素相同；Surfaces 2794对候选+1对像素相同。近重复候选不能直接等同真重复，尤其二维码纹理容易碰撞。

跨库精确重复0；跨库pHash候选3对，分别是BoofCV—Surfaces两对、ZVZ—Surfaces一对。已全部视觉复核为不同图/场景，记录在`datasets/scripts/qr_review_decisions.json`并绑定原SHA256；未发现BoofCV—ZVZ候选。该结论仅覆盖已下载三包，不涉及未取得的Roboflow或BarBeR，也不能证明裁剪/换视角同源完全不存在。

ZVZ官方CSV为train 513、valid 102、infer 306；原切分有89对检索候选跨集合，其中Special_0027(valid)与Special_0029(train)是已证实的精确重复。7个文件名前缀系列也均跨原集合。为避免泄漏，本项目不直接照搬这一切分：按文件名前缀系列、相同QR payload及未否决的近重复关系合并，整组分配。前缀系列是保守分组上界，不冒称已获得原拍摄会话ID。

已查看86张按类别抽样图片的标签叠加接触表，及全部3对跨库候选；没有逐张人工确认2443张真实来源或逐个重标1379个QR。人脸发现的20对精确/近重复已全部视觉复核，2个跨集合关联在训练侧隔离。精确/组交叉检查均为0，证据见acceptance_receipt.json；pHash无法保证覆盖全部同视频/大幅裁剪，因此仍保留残余风险。

## 13. 最终清单与划分

|用途|数据|图片|QR正例图片|QR实例|合法负例|状态|
|---|---|---:|---:|---:|---:|---|
|训练候选|ZVZ-real-512|607|97|97|510|仅小规模研究候选|
|验证候选|ZVZ-real-512|313|39|49|274|仅小规模研究候选|
|独立测试候选|BoofCV|536|536|1232|0|许可未放行|

**正式放行的独立测试集规模为0；536是冻结候选规模，不是已授权测试规模。** 没有为了交付三套数字而把许可待核实数据改名为已验收测试集。

自划分目标80%/20%，按组贪心兼顾总图数和QR正例数；实际607/313约66%/34%，因为Special整个来源系列313图进入验证，其余6个系列607图进入训练。QR正例97/39，训练只有97个QR实例；若硬凑80/20必须拆散保守来源组，本次不这样做。这个规模和域分布不足以支持可靠的通用轻量检测器训练结论。ZVZ原始infer字段保留，但在本项目外部BoofCV留出方案中不是独立测试，不得同时报告为未见过的官方测试结果。

BoofCV全体作为一个冻结外部测试域，不拆其旋转/曝光/相同物品系列给训练。按类别单独报告非标准/构造样本，不能把它们并入“独立实拍准确率”。测试候选仅做数据验收，未进行模型推断、调阈值或选优。

目录：

```text
datasets/
  raw/
    wider_face/*.zip
    ufdd/*.zip
    barber/                 # 预留，不下载
    boofcv/{qrcodes_v3.zip,extracted/}
    zvz/{ZVZ-real-512.zip,extracted/}
    qr_surfaces/{qr_codes_in_surfaces.zip,extracted/}
  processed/{wider_train,wider_val,ufdd}.jsonl
  processed/qr_{all,train,val,test_candidate}.jsonl
  manifests/                # 统计、来源快照、校验、缓存及图表
  scripts/                  # 可复现下载、转换、复核规则及报告生成
```

只读原始文件；清洗是清单排除而非物理删除。二维码`included`表示技术候选，`release_allowed=false`仍禁止正式使用；下游必须同时读取状态，不能单凭文件名“test”认定验收通过。人脸始终WIDER train/val、UFDD test，UFDD不得用于任何训练、阈值或选优。

## 14. 复现、恢复与验收证据

```powershell
python datasets/scripts/resume.py       # 人脸下载/验收恢复
python datasets/scripts/resume_qr.py    # 二维码三包下载/解压/清洗/汇总恢复
python datasets/scripts/finalize_preparation.py  # 离线重算交叉检查及文档
```

两个恢复入口有独立文件锁；不重复启动同类任务。分段HTTP支持续传和失败重试，ZIP完整后才标记verified；解压按成员CRC复用，图像解码按文件SHA缓存。STOP用于可控停止（当前解码/读取结束后提交），关机后重新执行入口恢复，无自启任务。脚本不加载包内pickle、不执行数据包内代码。

主要证据：`acceptance_receipt.json`（验收、磁盘、模型指纹）、`preparation_summary.json`及`face_final_statistics.json`、`qr_summary.json`、`qr_duplicate_pairs.json`、`qr_official_split_conflicts.json`、`qr_visuals/`、`*_download.json`、`*_extraction.json`、`qr_sources/`官方快照、`DELIVERY_SHA256.json`。`mendeley_files_verified.json`才是正确文件API记录；较早mendeley_files.json为错误端点响应，仅保留失败证据，不能作为许可或校验依据。

大型raw、processed、manifests已排除Git；脚本、复核决策与docs可提交。requirements未更改，环境依赖版本见验收校验清单。最终YuNet SHA256仍为`8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`；无模型训练、无正式算法修改、无权重覆盖。

## 15. 采用决策与未解决事项

1. **采用**：人脸WIDER Train/Val技术就绪；UFDD冻结独立测试候选。二维码保留ZVZ-real-512作为明确数据许可的研究用小规模训练/验证候选，保留BoofCV v3作为覆盖困难情况的外部测试候选。
2. **本阶段不采用**：QR Surfaces不能提供实拍定位真值；BarBeR暂缓；Roboflow按用户要求暂不处理。Dubská/Szentandrási原始来源与许可缺口仍未解除，不用第三方汇总许可补齐。额外检索的[ImageU QR Codes Dataset](https://github.com/ImageU/QR_codes_dataset)需要签署EULA申请；[QR-DN1.0论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC8627996/)描述的是水印提取/去噪QR及干净码目标，不是带场景定位四角的数据。本次未下载这两者，不将其算作已验收替代源。
3. **补充替代入口已核查**：[SE-barcode原始论文](https://www.computeroptics.ru/KO/PDF/KO48-4/480414.pdf)及官方FTP的readme/license均已核对；FTP可访问，许可为CC BY-SA 2.5。作者说明1813张图把实景中的所有条码替换成合成码，并非原始实拍QR监督。按本阶段不靠大量合成图补量的要求，不下载其图片包；本地只保留readme、license和入口探测记录。该1813是来源说明值，未作本地图片验收。
4. **未解决**：BoofCV regression ZIP明确许可；UFDD逐图图片许可；ZVZ与BoofCV独立原始采集/会话总数；全量逐角点人工质量审查；阈值检索之外同场景风险；二维码训练正例不足及自然场景多样性不足。没有用新增合成图或自动伪标签填补这些缺口。
5. **是否可正式启动二维码训练：否。** 文件和转换管线已完成，但许可闭环、独立测试放行和足够多样的训练正例尚未同时具备；当前清单可供复核/小样本方法可行性准备，不能承诺通用效果。下一阶段优先推进WIDER人脸训练适配（另行任务，不在本阶段训练），二维码先解决BoofCV许可并取得更多明确许可且有定位真值的真实来源，再冻结最终训练协议。
6. **实验公平性**：YuNet原始训练与WIDER相关，WIDER验证不能声称是YuNet完全未见域；UFDD即使冻结也必须说明来源关联及发现的重复已处理。二维码模型预训练集同样需另查，数据划分不自动消除预训练泄漏。
