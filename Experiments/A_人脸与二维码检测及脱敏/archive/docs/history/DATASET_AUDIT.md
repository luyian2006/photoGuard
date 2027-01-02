> 历史实验报告归档：日期、阶段结论和命令仅反映当时状态，不作为本次工程验收。未打包的原始数据证据仅标记原位置；不得运行训练/全量评价命令。

# PhotoGuard_A 公开数据集预审

<!-- PREPARATION_UPDATE_START -->
## 2026-12-08 实际准备后的审计修订（优先于下文历史方案）

本节根据实际完整文件验收修订；下文BarBeR训练/旧QR测试建议保留为历史审计，不再是当前执行方案。详细实测、哈希、许可和清单见DATASET_PREPARATION.md（历史证据位置：`DATASET_PREPARATION.md`，未纳入公开包）。

|来源|本次实际结果|当前决策|
|---|---|---|
|WIDER Train|12880原图，12876保留，156909有效框；4图在训练侧隔离|主要训练，技术就绪|
|WIDER Val|3226图、39112有效框|官方验证|
|UFDD|6424图、10895框，3450合法负例；逐图许可未闭环|冻结独立测试候选|
|BoofCV v3|562图全部可读；536检测图、1232有效真实四角；26纯解码图不用于定位|外部测试候选；单独ZIP许可未明确；含同场景/旋转和构造码，不等于536独立实拍|
|ZVZ-real-512|921图、137 QR正例、147 QR实例；去1精确副本后920图、136正例、146实例|研究用小规模训练/验证候选；607/313图，QR实例97/49|
|QR Surfaces v1|960图可读；100实拍候选、819合成图、41bitmap；实拍JSON没有定位字段|不采用为检测/四角监督来源|
|Roboflow QR v1|公开下载API需key，未取得文件；用户明确暂不处理|不继续下载，不计562为已验收|
|BarBeR|完整包网络不稳定；用户决定暂缓|不等待、不重复下载|

ZVZ包内数据LICENSE带CC BY 4.0及学术研究前置声明；商业适用性不放行。BoofCV项目代码许可不能覆盖其数据ZIP；Surfaces官方CC BY 4.0明确但缺实拍定位真值。来源：[BoofCV](https://boofcv.org/index.php?title=Performance:QrCode)、[ZVZ官方](https://github.com/abbyy/barcode_detection_benchmark)、[Surfaces官方v1](https://data.mendeley.com/datasets/m6mfwc52vk/1)。

ZVZ原CSV存在跨train/valid精确重复，重新按系列/同码/近重复组切分，不凑80/20比例。BoofCV整域留出且release_allowed=false；正式放行独立二维码测试图数为0，冻结候选536。跨库3对pHash碰撞已逐对否决；已纳入清单的组交叉和像素交叉均为0，仍不能保证没有漏检同场景。

明确结论：值得保留WIDER、UFDD及ZVZ/BoofCV候选；Surfaces不适合当前定位训练；二维码目前不具备正式训练条件，主要缺口是BoofCV许可和只有97个训练QR实例。下一阶段优先人脸训练适配，二维码继续补数据证据；本次没有训练或改正式算法。
<!-- PREPARATION_UPDATE_END -->

审计日期：2026-12-07（Asia/Shanghai）。范围：WIDER FACE、UFDD、BarBeR，以及分别核实的 Dubská / Szentandrási QR 数据。只做数据与训练可行性预审；未修改正式算法、未覆盖模型、未训练、未下载大型图片包。

## 1. 结论与采用决策

**数据验收结论：NEEDS REVISION；采用决策为CONDITIONAL（有条件采用），尚未达到可启动训练的数据验收状态。** WIDER FACE 和 UFDD 的原始标注已经实际下载并统计；其他数据主要完成官方文献、发布入口和代码核查。BarBeR 的真实 QR 实例数尚未取得，不能用 1,756 个二维条码替代。旧 QR 发布链接失效、UFDD 图片逐项授权尚未复核，是实质性缺口。

| 问题 | 明确决策 |
|---|---|
| A. 哪些值得采用？ | WIDER FACE：优先采用；UFDD：优先作为独立困难测试候选；BarBeR：有条件采用其精确 QR 子集。Dubská 与 Szentandrási：作为有来源记录的小型补充/留出域有价值，但先解决原始包、版本和授权。 |
| B. 哪些不值得采用？ | 不采用“全部 BarBeR 2D=QR”的数据；不将 BarBeR 和其组成集重复拼接扩容；不采用来源/许可无法确认的第三方重打包作为正式实验数据。暂缓单独下载旧 QR 全集及视频，不把它们当主训练库。没有证据认定任何一个原始数据集本身毫无价值。 |
| C. 谁训练、谁独立测试？ | 人脸：WIDER 官方 train 训练、val 开发验证，UFDD 全集冻结作跨数据集测试候选；WIDER test 保持官方盲测角色。QR：BarBeR 中排除整个 Brno 来源家族后用于训练/验证，Dubská+Szentandrási 作为同一来源家族整体留出；若剩余 QR 不足，不拆散留出集凑数，改为补充独立采集数据。 |
| D. 下一阶段优先路线？ | 先完成 BarBeR 标注获取、精确 QR 计数、四角检查和来源去重，再准备轻量 YOLO 四角/分割路线的小规模验证。保持 YuNet 2023mar 作为冻结基线，人脸训练列为第二优先。所有训练均以数据验收通过为前置条件。 |

原因：项目已有可运行的人脸检测器，而二维码四边形输出与误检控制更具项目特异性。WIDER 与 YuNet 训练来源相关，单纯在 WIDER 上提高分数不能证明项目泛化提升。BarBeR 提供 polygon 的优势明确，但目前不能承诺筛选后训练量足够。

## 2. 证据口径与实际执行边界

1. **SOURCE**：官方网页、作者论文或官方代码的声明，不代表本地实际可用量。
2. **MEASURED**：本次读取实际文件得到的数量；**DERIVED**：基于这些数量计算的比例。
3. **PROPOSED / ESTIMATE**：建议划分、资源预算，不是实验结果。
4. **UNVERIFIED**：未取得原始包或没有足够证据。网页 HTTP 200、文件 HEAD 200、下载完成、解压完成、图片可解码是不同层次。

实际执行：下载 3,591,642 字节的 WIDER 官方标注 ZIP，以及 UFDD README、391,013字节标注包、78,578字节information包；读取官方说明、BarBeR 转换代码、YuNet 训练说明与权重目录；校验本地 ONNX 哈希。未下载四库完整图片，未解码数据集图片，未执行图像去重或模型推理。所有库本次实际下载的数据集图片均为 **0 张**，不表示官方可下载图片数为零。

小型证据在 dataset_audit_evidence（历史证据位置：`dataset_audit_evidence/`，未纳入公开包）；WIDER 计数见 wider_counts.json（历史证据位置：`dataset_audit_evidence/wider_counts.json`，未纳入公开包）。复算脚本为 recount_annotations.py（历史证据位置：`dataset_audit_evidence/recount_annotations.py`，未纳入公开包），文件哈希清单见 manifest.json（历史证据位置：`dataset_audit_evidence/manifest.json`，未纳入公开包）。ZIP SHA256：`c7561e4f5e7a118c249e0a5c5c902b0de90bbf120d7da9fa28d99041f68a8a5c`。网络存在 TLS/连接中断，不能把所有工具访问失败都判为官方永久下线；旧 QR 重定向后的明确 404 单独记录。

## 3. 数据集详细对比

第四候选项拆为两行，避免混淆原始来源。

| 数据集 | 图片与实例数量、类别 | 实际下载/可用性 | 官方划分 | 标注适配与当前结论 |
|---|---|---|---|---|
| WIDER FACE | SOURCE：32,203 图、393,703 人脸，61 个事件类别（不是 61 类检测目标）。MEASURED：train 12,880 图/159,420 框；val 3,226 图/39,708 框；test 清单 16,097 图，测试框不公开 | 官方标注 ZIP 已获取；官方链接的 HF val ZIP HEAD 200，362,752,168 字节；train/test 镜像请求连接失败，完整图片数量未核实 | 按事件约 40%/10%/50%；train/val 标签公开，test 需提交结果 | 原生 xywh→bbox，低难度；必须处理 invalid、零框占位和官方评估 ignore |
| UFDD | MEASURED：发行标注6,424图/10,895框，含3,450张零框干扰图。官方information一致；论文正文6,425/10,897与发行版冲突，以发行版为准。类别face | 官网HTTPS证书不匹配；官方云盘目录200；README、标注及information已下载，623.8MB图片包未下载 | 发行目录仅UFDD_val.zip与辅助文件；标注有完整val与woDistractor版本，**没有独立train/test或十折名单**。论文internal十折是协议说明 | TXT/MAT；TXT每框9列，前4列按xywh解释、后5列全零且语义未说明；课程独立测试候选，坐标基准仍需评估代码/叠图核实 |
| BarBeR | SOURCE：8,748 图/9,818 框；8,062 个 1D、1,756 个 2D；18 个码制+未识别 1D 共19类。**QR 图数、QR 实例数均待核实** | 官网200；需要账号登录才能下载。本次无 VIA 数据文件，不能提供实测 QR 总数 | 官方工程按文件名哈希+salt生成 train/val/test，可交叉验证；不等于固定且无泄漏的官方图像分组 | VIA polygon，官方说明每码四顶点；代码还处理 rect。字段可核实，实际缺失率未核实 |
| Dubská QR | 原始 #1=410、#2=400 是第三方线索，尚未以原始包确认。BarBeR 作者 Table 1 确认其收录版本810图/806个2D实例，不等于原始GT总数 | 原项目链接重定向后404；论文可定位，全文访问受限；论文脚注 medusa 地址本次502 | 原始发布划分未核实；不能把两种拍摄集自动叫 train/test | 第三方称全局CSV+旋转框/坐标+QR原图；未取得原始CSV，不能确认四角字段或可无损转换 |
| Szentandrási QR | 第三方称116图；BarBeR收录90图/225个2D实例，范围和分辨率也不同；**两者不能互换** | 学校官方论文记录200；旧数据发布页重定向后404，原始图片包未获取 | 未核实固定划分 | 第三方称CSV和QR原图；原始字段、角点数量、坐标顺序待核实；BarBeR重标版四边形不能冒充原始GT |

UFDD 数量冲突依据：[论文正文、Table 1/2](https://arxiv.org/pdf/1804.10275)。BarBeR 组成数量依据：[作者论文 Table 1](https://federicobolelli.it/media/publications/pdfs/2024icpr_barber.pdf)。Dubská/Szentandrási 的“2D实例数”仍不是本次逐条验证的 QR 数量。

### 3.1 官方下载与访问状态

| 数据 | 原始/官方指向入口 | 本次状态、账号与协议 |
|---|---|---|
| WIDER | [官方项目HTTP](http://shuoyang1213.me/WIDERFACE/)、[标注ZIP](http://shuoyang1213.me/WIDERFACE/support/bbx_annotation/wider_face_split.zip) | HTTP200；HTTPS证书域名不匹配。标注无需注册即可下载；未出现人工申请步骤 |
| WIDER train | [Google Drive](https://drive.google.com/file/d/15hGDLhsx8bLgLcIRD5DhYt5iBxnjNF1M/view)、[官方链接的HF镜像](https://huggingface.co/datasets/wider_face/blob/main/data/WIDER_train.zip) | 页面链接已核实，完整下载未完成；HF本次连接失败；云盘可能受登录/配额影响，未验证 |
| WIDER val | [Google Drive](https://drive.google.com/file/d/1GUCogbp16PMGa39thoMMeWxp7Rp5oM8Q/view)、[HF镜像](https://huggingface.co/datasets/wider_face/blob/main/data/WIDER_val.zip) | HF文件HEAD200，无身份认证请求；不是图片解码验收 |
| WIDER test | [Google Drive](https://drive.google.com/file/d/1HIfDbVEWKmsYKJZm4lchTBDLW5N7dY5T/view)、[HF镜像](https://huggingface.co/datasets/wider_face/blob/main/data/WIDER_test.zip) | 链接存在，下载待核实；官方测试标注隐藏 |
| UFDD | [项目页](https://ufdd.info/)、[站点源码](https://github.com/hadgend/UFDD/blob/gh-pages/index.html)、[Google Drive数据目录](https://drive.google.com/drive/folders/13HMDDhq-hglX3k6UdIU967_e75k68Lk1?usp=sharing)、[百度数据](https://pan.baidu.com/s/1uMI3rYKrVgMnGJVZGbEaGg) | 源码及Google目录公开可读；通过Google usercontent域成功匿名下载小型文件，无注册/申请；README规定下载即接受使用条款。百度入口本次未核实 |
| BarBeR | [官方发布页](https://ditto.ing.unimore.it/barber/)、[官方仓库](https://github.com/Henvezz95/BarBeR) | 页面200，明确需注册/登录；没有绕过账号门槛。登录后的包地址、协议和版本清单待核实 |
| Dubská | [原始发布页](http://www.fit.vutbr.cz/research/groups/graph/pclines/pub_page.php?id=2012-JRTIP-MatrixCode)、[论文DOI](https://doi.org/10.1007/s11554-013-0325-6)、[论文脚注入口](http://medusa.fit.vutbr.cz/pclines/) | 原始页迁移到 `www.fit.vut.cz/research/group/graph/public/pclines/…` 后404；medusa本次502。是否需协议/注册未知 |
| Szentandrási | [原始发布页](http://www.fit.vutbr.cz/research/groups/graph/pclines/pub_page.php?id=2012-SCCG-QRtiles)、[学校论文记录](https://www.fit.vut.cz/research/result/c91506/.en)、[论文DOI](https://doi.org/10.1145/2448531.2448548) | 学校记录可核实作者、题名与2012会议；旧数据页404；ACM全文本次未读到，原始下载要求未知 |

### 3.2 许可、课程适用性与引用

| 数据 | 许可证据 | 非商业课程 | 商业用途 | 应引用 |
|---|---|---|---|---|
| WIDER | 官方页写 `Creative Common License (cc by-nc-nd)`；未在该页明确版本 | 可作为非商业研究训练/评价候选，保留署名；ND涉及修改后材料分发，转换标注/增强图片是否可对外共享应核实，先只保存原始链接和转换流程 | 不应按现有NC条款批准商业数据使用；需另获授权 | Yang, Luo, Loy, Tang. *WIDER FACE: A Face Detection Benchmark*, CVPR 2016，[论文](https://arxiv.org/abs/1511.06523) |
| UFDD | 已读官方README：标注仅限学术用途；图片须按image_source.json逐一遵循作者许可，发布者不保证每图许可正确 | 适合学术课程测试，但仍需逐图核查图片许可并保留来源；下载即接受条款 | 标注academic-only，商业项目不采用；图片也无统一商业授权 | Nada, Sindagi, Zhang, Patel. *Pushing the Limits of Unconstrained Face Detection: a Challenge Dataset and Baseline Results*, 2018，[论文](https://arxiv.org/abs/1804.10275) |
| BarBeR | 当前官网导航明确链接 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)；仓库代码AGPL-3.0；汇编数据仍须核查各原始来源权利 | 有条件适合非商业课程，保留署名、变更说明，分享适用改编材料遵循SA；下载时存协议快照 | NC数据不可直接商用；代码许可不能覆盖图片权利 | Vezzali et al. *BarBeR: A Barcode Benchmarking Repository*, ICPR 2024；官网还要求2025综述 *State-of-the-art review and benchmarking of barcode localization methods*, [DOI](https://doi.org/10.1016/j.engappai.2025.110259) |
| Dubská | 原始数据许可未取得；第三方CC BY 4.0标签不能作为确认 | 待原始许可或作者书面说明；通过BarBeR取得的版本按其条款及来源限制审查 | 未核实，不批准 | Dubská, Herout, Havel. *Real-time precise detection of regular grids and matrix codes*, DOI 10.1007/s11554-013-0325-6；2013在线、2016卷期 |
| Szentandrási | 同样未取得原始数据许可，不能从论文版权推导数据许可 | 待核实；不得因“课程”跳过授权缺口 | 未核实，不批准 | Szentandrási, Herout, Dubská. *Fast detection and recognition of QR codes in high-resolution images*, SCCG 2012，DOI 10.1145/2448531.2448548；学校记录使用作者现姓 Juránková |

代码、checkpoint、数据图片、标注分别记许可。BarBeR转换脚本的license名称为NonCommercial-ShareAlike，但URL却写BY 4.0，存在**元数据自相矛盾**；应以正式发布许可和原始来源审查为依据，不能沿用导出JSON里的URL认定商用开放。

## 4. 标注兼容性与质量核验

### 4.1 WIDER FACE：已实际读取官方TXT

每张图三段：相对路径；框数N；N行 `x y w h blur expression illumination invalid occlusion pose`。来源为ZIP内readme和TXT。类别固定face，事件类别来自路径；没有原生五点关键点。

| 字段 | 值 |
|---|---|
| blur | 0清晰、1普通模糊、2严重模糊 |
| expression | 0典型、1夸张 |
| illumination | 0正常、1极端 |
| invalid | 0有效、1无效；按逐框字段保留，不能整张图直接扔掉 |
| occlusion | 0无、1部分、2严重 |
| pose | 0典型、1非典型；不是连续偏航角 |

转换为 `[x,y,x+w,y+h]` 浮点bbox，内部约定半开边界；完成图片加载后再判断越界，不因无图片就假定框均在图内。训练保留困难但有效目标，invalid进入ignore管理；不要把删除的invalid区域当可靠背景。官方easy/medium/hard通过评估工具的GT子集实现，不能用单一尺寸阈值替代，也不能将本报告过滤规则冒充官方AP评估规则。

| MEASURED项目 | train | val |
|---|---:|---:|
| 图片路径/唯一图片路径 | 12,880/12,880 | 3,226/3,226 |
| 声明框数总和 | 159,420 | 39,708 |
| invalid!=0 | 2,399 | 585 |
| w<=0或h<=0 | 27 | 11 |
| invalid==0且w,h>0的几何候选框 | 156,994 | 39,112 |
| 零人脸图/附带全零占位行 | 4/4 | 0/0 |

这些框已逐行确认10列；占位行不计入人脸数。几何候选框仍未验证图片存在、边界、视觉准确性，不等于最终有效训练实例。原始invalid占比约1.50%和1.47%，未见仅据该字段就认定“海量无效标注”的依据。

### 4.2 UFDD：已读取发行标注和使用条款

官方云盘 `UFDD-V1-05042018` 的README更新日期为2018-05-11，列出 `UFDD_val.zip`、`UFDD-annotationfile.zip`、`UFDD_information.zip`。本次已取得后两个小包及README，未下载图片。原始文件链接：[README](https://drive.google.com/file/d/1jSa_4O6k5knELVKhBVdL9Ma_WQlxJ3ys/view)、[标注](https://drive.google.com/file/d/1aGR7FryrRuS86S9LBAqFksy-QDqsgBRV/view)、[information](https://drive.google.com/file/d/1bZGzDx_CgNnxoRdLnmMLiZ3F9k5lnY4J/view)。本地统计见 ufdd_counts.json（历史证据位置：`dataset_audit_evidence/ufdd_counts.json`，未纳入公开包）。

| MEASURED项目 | 完整val | woDistractor |
|---|---:|---:|
| 唯一图片路径 | 6,424 | 2,974 |
| 人脸框 | 10,895 | 10,895 |
| 零框图片 | 3,450 | 0 |
| 非正宽高框 | 0 | 0 |
| 每框字段数 | 9 | 9 |
| 前4列之后的5列 | 全部为0 | 全部为0 |

TXT结构为图片路径、框数、逐框数值；例如 `rain/rain_00001.jpg` 有一框 `484 323 101 141 0 0 0 0 0`。前4列按xywh使用的解释与框数据一致，但精确0/1基边界约定仍需官方评估代码或叠图确认；**不能按WIDER的10列格式强行解释9列，也不能把尾部全零当作“所有人脸清晰且无遮挡”**。MAT也随包提供，本次计数以TXT为准；无明确ignore字段语义。转换难度低至中等。

论文说明多人标注后聚合平均bbox；目标是可辨认人脸。零框干扰图应保留。按目录实测：rain628、snow680、haze442、focus205、motion312、illumination612、lens95、distractor3450，focus+motion=517。官方information为6,424/10,895，解决本次发行版本的数量口径，不再采用正文6,425/10,897。未看到train/test标注或十折清单；woDistractor是删负例后的同一集合，不是独立测试集。

`image_source.json` 实际有6,441条记录，其中4,345条url为`-`；记录数与标注图片数不相等，必须按imgname匹配而非行号对应，处理大小写和历史残留。缺URL不等于无授权，但需要逐项核查。README只授予标注学术使用范围，并要求遵循每图作者许可，不能按统一CC BY商用。

### 4.3 BarBeR：字段已由官方代码验证，QR数量未完成

[官方转换脚本](https://github.com/Henvezz95/BarBeR/blob/main/python/generate_coco_annotations.py)读取：

```text
_via_img_metadata -> image_key
  filename
  regions[]
    shape_attributes: name, all_points_x[], all_points_y[]
    region_attributes: Type, PPE, String
```

脚本原始类型实际使用 `QR`、`DATAMATRIX`、`AZTEC`、`PDF417`、`2D`。官方页面展示的“QR Code”是码制名称，不能不看原始字典就硬写 `Type == "QR Code"`。现有官方COCO转换会把这些全部归入类别2（2D），**本项目不能直接使用其2D标签训练QR检测**。

正确计数方案（未执行）：先输出所有Type原值频数；只接受经字典确认的QR别名（当前代码证据为`QR`），未知`2D`人工复核；分别统计QR region数、含至少一个QR的唯一图片数、合格四角数、缺图数、损坏图数、重复剔除数、按原始来源分组后的数。混合码图片保留全部QR标注，其他码可作困难负例，但需人工检查未标QR。不能仅保留可解码QR，否则与隐私遮挡任务不符。

官方说明每实例四顶点，但代码支持`rect(x,y,width,height)`；rect转四角只是矩形，不能恢复透视角点。到手后需检查非4顶点、重复点、自交、面积为0、越界、折叠纸面、曲面码和缺失Type。PPE/String缺失不能据此删除位置正确的QR。不能将`float(PPE)`解析失败静默丢弃；解析器应保留原值和缺失原因。

### 4.4 两个旧QR集必须分别验收

1. Dubská：以JRTIP论文及其原项目页为来源；第三方所称410+400、CSV旋转框、视频集都尚未用原始文件复算。BarBeR的810图/806个标注不能证明“四张无QR”，可能是未标、筛选或版本差异。
2. Szentandrási：学校记录确认独立SCCG论文及其公开数据意图；原始包未获得。第三方116图与BarBeR90图/225实例冲突，不能选择较大数作为训练预算。
3. 二者CSV若提供真实四角则直接转polygon；若只有旋转矩形则保留`geometry_source=rotated_rect`，若只有轴对齐框则只适合定位训练或人工补四角。没有证据时不输出伪造角点字段模板。
4. [第三方索引](https://github.com/BenSouchet/barcode-datasets)仅用于找回旧链接，未用其许可/数量作为正式验收结论。

### 4.5 推荐统一中间格式（本次不实现转换）

采用COCO风格JSON并扩展来源和质量字段，原始标注只读保存：

```json
{
  "images": [{"id": "source:original_id", "file_name": "relative/path.jpg",
    "width": 1024, "height": 768, "source_dataset": "dataset_name",
    "source_version": "release_or_hash", "original_id": "source_id",
    "sha256": "computed_on_ingest", "group_id": "scene_or_duplicate_cluster",
    "split": "unassigned", "license_id": "verified_license"}],
  "annotations": [{"id": "source:ann_id", "image_id": "source:original_id",
    "category_id": 2, "bbox": [100, 100, 100, 100],
    "segmentation": [[100,100,200,100,200,200,100,200]],
    "ignore": false, "iscrowd": 0, "geometry_source": "original_polygon",
    "attributes": {"blur": null, "occlusion": null, "ppe": null},
    "raw_annotation_ref": "source_file_and_record"}],
  "categories": [{"id": 1, "name": "face"}, {"id": 2, "name": "qr"}]
}
```

上例仅为设计示例，不是实测样本。COCO bbox为像素xywh；面向现有接口时显式转xyxy。QR polygon保留原始四角并建立规范顺时针顺序；起点可按几何规则固定，但旋转对称下四点回归需循环匹配/一致排序，不能随意把图像左上当QR语义左上。`ignore`不等于`iscrowd`，评估器需显式实现。未知属性用null，不能补0。EXIF校正、缩放、裁剪对图片与所有点同步应用；保存变换矩阵和原始坐标，训练归一化坐标只作派生文件。

## 5. 尺寸、困难样本与重复风险

### 5.1 已知与未测量的分布

| 项目 | WIDER | UFDD | BarBeR | 两个旧QR集 |
|---|---|---|---|---|
| 图片尺寸 | 未读图片，宽高/像素数分布未测 | 论文称整理后宽1024并保持宽高比；实际分布未测 | 官方称200×141至5984×3376；这是一对最小/最大样本尺寸，不是完整分布 | 原始尺寸分布未测；BarBeR收录Dubská范围402×604至2560×1440，Szentandrási为1024×768至4752×3168，仅代表收录版 |
| 小目标 | 已从bbox计算，见下表 | TXT中5,390/10,895个框满足√(w×h)<32，49.47%；未核实图像尺度 | QR小目标比例未计算；2D PPE范围1.21–71.1不能变成QR小目标比例 | 未计算 |
| 模糊/遮挡/倾斜 | 从官方标签统计；不是视觉复核 | 有论文七组统计，非逐脸遮挡/倾斜比例 | 有困难场景描述，无QR分组准确比例 | 可作为角度场景候选，原始比例未知 |
| 缺图、损坏、漏标 | 未读图片，未完成 | 未完成 | 未完成 | 未完成 |

WIDER以下比例分母分别为156,994与39,112个几何候选框，使用**原始标注尺度**；不是图片比例，也不是resize到640后的比例（DERIVED）：

| 条件 | train | val |
|---|---:|---:|
| √(w×h)<32，小目标定义 | 73.18% | 72.05% |
| min(w,h)<16 | 49.61% | 49.48% |
| blur∈{1,2} | 86.40% | 86.28% |
| blur=2 | 60.42% | 59.75% |
| occlusion∈{1,2} | 40.04% | 40.10% |
| occlusion=2 | 22.46% | 21.95% |
| pose=1 | 3.82% | 4.19% |

类别可重叠，不应把模糊、遮挡比例相加为总困难比例。复杂背景比例未定义、未统计。

UFDD论文Table 2：雨628、雪680、雾442、模糊517、光照612、镜头遮挡95、干扰3450，总和6424。按该表分母计算分别约9.78%、10.59%、6.88%、8.05%、9.53%、1.48%、53.70%；本次发行标注的目录计数已复核与该表一致；不代表模糊仅存在于“模糊”组。论文称清理过近重复、经多人框聚合，不等于跨WIDER去重已完成。

BarBeR论文称8,096个实例由解码系统辅助标注，1,722个不可解码实例手工标注，后者约17.54%，可能缺PPE。这是**全部条码**的标注来源比例，既不是QR困难比例，也不是无效标注率。定位任务应允许不能解码但位置可见的QR。

### 5.2 重复与泄漏

| 风险 | 证据与处置 |
|---|---|
| BarBeR与Dubská/Szentandrási | 论文明确包含，属于已确认来源重叠；外部原始包不能再直接并入。重标、改名、重编码都不产生独立图像 |
| Dubská与Szentandrási相互关系 | 同研究团队、相关拍摄资源，存在同源风险；是否逐像素相同未检查，不能断言全不重叠。先作为一个Brno来源家族 |
| 视频/连拍/同码同场景 | Dubská视频是额外候选而非810张静态图的简单扩充；若后续采用须按完整视频/拍摄会话分组。其他库无完整会话ID时需要近重复聚类+人工判断 |
| WIDER与UFDD | 都有网络采图来源，跨库重叠可能存在；未做实测哈希，不能承诺UFDD与YuNet数据严格独立 |
| BarBeR官方切分脚本 | 按文件名+salt哈希划分，名字不同的近似图仍可能跨集合；按basename构建路径还可能掩盖跨来源同名文件。需来源命名空间和内容分组 |
| 项目已有test_real/演示图 | 已用于开发和诊断，不作最终盲测；需另建未参与调参的授权场景测试集 |

后续流程：原文件SHA256→规范化解码像素hash→缩放/旋转感知的pHash或特征检索→人工核实候选→形成连通分组；同时利用来源URL、文件序列、视频ID、同一物理码/打印模板/背景。相同内容编码不是充分的重复证明，不同编码也不保证场景独立。裁剪、增强、合成衍生图继承父图group_id，**先分组划分再生成增强**。当前未运行此流程，没有去重数量。

## 6. 推荐训练、验证和测试协议

### 6.1 人脸

1. WIDER官方train为主训练集；val只用于超参数、阈值和checkpoint选择；test不参与调参。若发现跨官方split的同源组，保持官方基准原始名单用于可比报告，同时在项目清洁协议中从训练侧移除冲突图，记录差异，不偷偷重写官方测试。
2. UFDD优先全量冻结为external测试；不得同时用其图片训练、调阈值或选增强策略。论文internal十折可作为**另一个独立实验协议**，需核实发行折名单，不把10-fold描述写成固定train/val/test。第一轮不建议同时开展internal实验。
3. 如果日后确需UFDD适配训练：必须在看测试结果前按场景/重复组、七条件分层另设70/15/15（项目自定义，非官方）；独立测试角色改由新收集的授权数据承担，不能继续把完整UFDD称独立测试。
4. YuNet官方工程明确使用WIDER训练数据（历史版本重标注，当前为SCRFD labelv2）。因此WIDER train不用于评价现有YuNet；WIDER val只能作同源基准，不能称“未知数据泛化”。未拿到2023mar完整训练清单前，不宣称其从未见过某张val/test图。
5. 最终比较固定原始YuNet、候选模型的输入尺寸、后处理、阈值选择规则；阈值只在验证集选择。报告AP、固定FPPI下召回、小脸召回、每图误检，另做隐私遮挡覆盖率。UFDD含大量负例，不只看有脸图片AP。

### 6.2 二维码

1. 获取BarBeR原始VIA，仅从原始Type筛QR；统计有效四角实例和含QR图片，记录非QR负例。保留原始来源，禁止使用官方二分类COCO直接充当QR标签。
2. **推荐的来源留出方案**：Dubská+Szentandrási及其在BarBeR中的所有对应图、近重复和同拍摄组整体设为测试域。BarBeR剩余合格QR来源分组后约80%训练/20%验证；最终数字由group决定，不强凑比例。该测试是BarBeR内部的“来源留出测试”，不是完全独立新采集测试。
3. 真正项目外部测试使用与这些来源和开发过程独立的新采集授权照片；包含多人脸、多QR、小码、倾斜、屏幕、印刷、遮挡及无QR干扰。当前没有该数据，不编造规模或结果。拍摄会话整体留出，开发者不逐图反复调参。
4. Dubská/Szentandrási也可以补训练，但那是替代方案：必须事先另留一个完全不同来源/独立采集测试集，把Brno家族只放train/val侧；同时从BarBeR中去掉重复副本。**本次优先方案不将它们用于训练**，以保住一个完整域的公平测试。
5. 如果剔除Brno后QR量少、场景单一，结论是数据不足；优先补授权真实样本，合成二维码仅作为训练增强，真实测试不能用合成图替代。没有样本数前不承诺YOLO能泛化。
6. QR指标同时包含bbox定位召回、polygon IoU、角点归一化误差、目标覆盖率和负例FP/image。检测成功不以解码成功为前提，符合本项目“不解码”目标。

## 7. 与现有模型的训练兼容性

### 7.1 YuNet 2023mar

本地 `models/face_detection_yunet.onnx` 实测SHA256为 `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`，与项目README记录一致，大小232,589字节。权重未修改。

| 问题 | 核查结论 |
|---|---|
| 有官方训练工程吗？ | 有：[ShiqiYu/libfacedetection.train](https://github.com/ShiqiYu/libfacedetection.train)，OpenCV Zoo明确指向它。当前为直接PyTorch工程，不能沿用历史MMDetection安装说明作为当前要求 |
| 当前工程能取得checkpoint吗？ | 官方树确实列出 `weights/yunet_n.pth`、`weights/yunet_s.pth`，README给出加载、续训和导出方法；已核实存在，未进行反序列化/键形状/数值等价验收 |
| 是2023mar对应checkpoint吗？ | **未证明**。Zoo README中的model-source链接仍指历史commit `a61a428929148171b488f024b5d6774f93cdbc13`；其README评估值和旧训练架构不应自动等同于2023mar。当前权重同名YuNet也不等于原ONNX可逆恢复 |
| ONNX可直接微调吗？ | 不能把推理ONNX当作官方PyTorch训练checkpoint直接resume。即使能技术性导入图，也不等于恢复训练状态、原结构和损失；本项目不建议ONNX反向转换训练路线 |
| 必须从零重训吗？ | 不必一概而论。先锁定对应结构/commit并验证官方checkpoint；兼容时可以迁移/微调。找不到2023mar对应权重时，可用当前官方checkpoint训练一个明确标识的新YuNet变体；若连结构/权重兼容性也不能保证，再从官方训练代码随机初始化重训。不能称后两者为“2023mar精确续训” |
| bbox够训练吗？ | 项目任务只需bbox，但官方YuNet训练含5点关键点分支；WIDER原始TXT不提供这些点。当前官方用SCRFD labelv2，历史工程用RetinaFace重标。需要核实重标许可、数据映射和无关键点目标的loss mask；不能用零坐标伪造五点标签 |
| 导出能替换现有模型吗？ | 当前导出文档包含cls/obj/bbox/kps的8/16/32步幅输出。仍需验证BGR/RGB、数值尺度、动态尺寸、节点名/形状、解码/NMS及OpenCV FaceDetectorYN兼容。能导出ONNX不等于可直接替换 |

来源：[Zoo YuNet说明](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)、[历史训练说明](https://github.com/ShiqiYu/libfacedetection.train/blob/a61a428929148171b488f024b5d6774f93cdbc13/README.md)、[当前训练说明](https://github.com/ShiqiYu/libfacedetection.train)。当前Zoo还列2026may动态形状模型；本次基线仍固定2023mar，不自动升级。Zoo模型目录MIT，当前训练代码BSD-3-Clause；这些许可不能代替训练数据许可。

### 7.2 轻量YOLO二维码路线

轻量YOLO适合作为QR定位模型候选，单类检测可直接利用polygon外接bbox，但**普通detect只输出轴对齐bbox，不能完成真实四角要求**。

| 路线 | 能否满足四角 | 复杂度与适用性 |
|---|---|---|
| nano detect + 角点细化 | 需第二阶段检测/回归四角；框直接取四角不合格 | 定位基线低成本；工程中等，须单独评价细化失败 |
| nano pose，自定义4关键点 | 可输出任意透视四边形 | 推荐候选之一；需角点顺序一致、翻转映射、不可见点标志及旋转对称处理 |
| nano segment + 轮廓四边形拟合 | mask可派生四边形，但拟合可能失败 | 标注polygon适配自然；推荐优先做格式可行性验证，需处理曲面、遮挡、轮廓多点 |
| nano OBB | 输出旋转矩形，不是任意透视四边形 | 适合粗定位/方向基线；不能因标签输入8个数就认为模型预测自由四角 |

依据：[检测/分割等任务配置](https://docs.ultralytics.com/usage/cfg)、[OBB任务](https://docs.ultralytics.com/tasks/obb)、[OBB标注](https://docs.ultralytics.com/datasets/obb)。选择具体YOLO版本时固定版本与checkpoint哈希，不以最新型号作为唯一标准。Ultralytics当前提供AGPL-3.0/Enterprise路径，[官方许可页](https://www.ultralytics.com/license)将大学课程列入开放源码适用场景；商业闭源产品需另审查，数据NC限制仍然独立存在。

### 7.3 GPU、成本和工程预算

下表全部为 **ESTIMATE：规划起点，不是官方最低配置或本机实测**。未探测本机GPU，未安装训练环境，未运行profiling。

| 方案 | 建议资源起点 | 训练成本规划 | 工程工作量估计 |
|---|---|---|---|
| nano QR detect，640输入、batch8–16、AMP | 6–8GB显存较稳妥；4GB可能需降batch | 数千图100–200 epoch，数小时量级候选；按实际吞吐重算 | 基础流程约2–4人日，不含标注整理 |
| nano QR pose/segment，640输入、batch4–8 | 8–12GB；1024/1280输入建议12–24GB或减batch | 小时至一两天预算区间，mask/高分辨率成本更高 | 约4–8人日，主要在角点/轮廓与评估 |
| YuNet兼容checkpoint微调，640输入、batch8–16 | 8–12GB规划；模型参数小不代表激活显存可忽略 | 几十至百轮，数小时至一天预算，受数据加载影响 | 约3–7人日，另加checkpoint追溯时间 |
| YuNet从头训练复现 | 8–16GB规划，可降batch/梯度累积 | 当前官方示例640 epoch、batch16；WIDER train约805 step/epoch，即约515,200 step；未知实测step耗时，不能给固定GPU小时 | 约1–2周工程预算，含旧新结构、loss、导出与复现排错 |

成本公式：`GPU小时 = epoch × ceil(N_train / batch) × 秒/step / 3600`，再加验证与数据加载；云费用乘实际租价。本次不编造价格或吞吐。未来获准训练后先用独立环境做少量样本的内存/吞吐测量；现有Python3.13推理环境不应直接承担旧工程依赖迁移。

## 8. 下一阶段验收清单与未决项

| 优先级 | 尚未核实 | 最小材料/动作 | 对决策的影响 |
|---|---|---|---|
| P0 | BarBeR真实QR图数/实例数、19类频数、rect比例、四角有效率 | 登录官方下载原始VIA JSON及版本/许可说明；先无需全图，执行Type与几何统计 | 未完成前不能批准QR训练规模与最终划分 |
| P0 | 两个旧QR集原始许可、数量、CSV字段和版本差异 | 找作者官方迁移页或索取README/CSV样例/包清单；核实116与90、810与806差异 | 决定能否单独采用、是否仅用BarBeR重标版 |
| P0 | UFDD图片实际可用量、逐图许可及坐标基准 | 发行标注已确认6424/10895；下一步仅分批图像验收、source记录匹配和官方评估代码核查 | 决定能否正式接受为独立测试；原始train/test不存在于本次发行清单 |
| P0 | 同源/视频/近似图片跨集合 | 逐库阶段性下载，建立hash与来源group；人工检查相似候选 | 无此项不能声称严格无泄漏 |
| P1 | 图片存在性、解码、尺寸和QR尺寸分布 | 分批图片验收；输出宽高/P10/P50/P90、原图和训练尺度下目标大小 | 决定输入尺度、切片策略、真实可用数量 |
| P1 | YuNet2023mar精确checkpoint映射 | 官方历史commit/权重/导出配置；核对键和形状、固定样本推理等价性 | 决定微调原变体还是训练新变体 |
| P1 | 关键点重标注许可与loss mask | SCRFD/RetinaFace原始说明及训练代码字段核对 | bbox可训练不等于当前多任务loader直接可用 |
| P1 | 新项目外部测试集 | 新拍摄授权图，按拍摄会话隔离；现有演示图不得充任盲测 | 支撑真实项目泛化结论 |
| P2 | 显存与训练时间 | 获准训练后测单step与峰值显存 | 本次预算只能规划，不能作为实验结果 |

### 关键结论的反向检查

1. “BarBeR足够训练QR”最可能错在把2D当QR，以及留出Brno后有效量骤减；本次明确保留数量待核实，不做规模承诺。
2. “UFDD天然独立”最可能错在网络来源重复或用于调参；本次仅建议冻结，独立性仍需跨库去重和使用记录证明。
3. “官方YuNet checkpoint可直接续训2023mar”最可能错在不同代结构、训练标签和导出接口；本次未声称精确兼容。
4. “公开数据可以商用”最可能错在代码与数据许可混用；WIDER/BarBeR的NC、UFDD/旧QR的许可限制与缺口分别列出。

本报告完成的是可追溯的**预审及实验设计**，不是完整数据接收验收。当前最应投入的工作是解决QR标注与来源、冻结公平测试协议；不是立即扩大训练或下载规模。
