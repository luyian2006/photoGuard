# A 最终本地交付验收

> 轻量修正补充：见 [A_LIGHTWEIGHT_REVISION.md](A_LIGHTWEIGHT_REVISION.md)。本轮19项单元、API修复示例及六场景回归已执行；冻结examples/expected、docs/evidence和依赖锁保持不变。下文42项及17单元为原冻结验收记录，保留原口径。九项要求仍满足本地交付，C正式联调及公开发布许可仍待确认。

2026-12-17（Asia/Shanghai）。**PASS WITH MINOR ISSUES（本地功能与接口验收；尚未提交、未由C正式联调确认、公开许可未最终放行）**。

原始9项均具备本地材料和实测证据，正式模型到PNG、兼容接口、独立CPU环境通过。保留项是已知检测局限、团队sources/geometry确认和发布许可；不冒称自动保护全部隐私。冻结依据main `55d2ed8fc4fff630baa4ed00ddb3240127d587ed`，四份原始A.md及C契约在docs/frozen/，原本地API原样保留。冻结清单中的建议视为参考，执行边界以用户本次请求为准。

## 九项矩阵

|周次|原始需求|实际文件路径|实测证据（A/docs/evidence/）|验收状态|
|---|---|---|---|---|
|Week 1|冻结版接口说明|A/API.md；A/docs/frozen/API.original.md|standalone.json：9个核心签名兼容；e2e.json：C序列化|本地PASS；未提交/C未确认|
|Week 1|源码：人脸、二维码、Mask、脱敏和CLI|A/algorithms/*.py；A/demo.py|unit.log；e2e.json；cli.log|本地PASS；未提交/C未确认|
|Week 1|模型、获取、来源许可和依赖|A/models/README.md；manifest.json；A/requirements*.txt|model_inventory.json；environment.json；pip_check.log|本地PASS；未提交/C未确认|
|Week 1|最小Python或CLI示例|A/examples/minimal.py；A/README.md|minimal.log；cli.log|本地PASS；未提交/C未确认|
|Week 1|回归记录与可共享合成样例|A/tests/test_contract.py；A/examples/|unit.log；e2e.json；synthetic_failure.json|本地PASS；未提交/C未确认|
|Week 2|供C读取真实候选的联调运行材料|A/API.md；A/examples/expected/mixed/detections.json；C_display.json|e2e.json；standalone.json；未由C正式联调确认|本地PASS；未提交/C未确认|
|Week 2|区域选择、Mask、脱敏和PNG预期结果|A/examples/expected/；A/tools/acceptance.py|6场景×3选择×3方式PNG实际回读；e2e.json|本地PASS；未提交/C未确认|
|Week 3|人脸/QR验证、回归和典型错误案例|A/docs/EXPERIMENT_AND_INTEGRATION_REPORT.md；history/；A/examples/qr_fullframe_failure*|cache_regression.json；synthetic_failure.json；合成误报预览|本地PASS；未提交/C未确认|
|Week 4|安装、模型获取和独立CLI答辩演示|A/README.md；A/models/README.md；A/requirements.lock.txt|pip_check.log；environment.json；minimal.log；cli.log|本地PASS；未提交/C未确认|

## 最终模型与算法

YuNet B_F4动态ONNX，原图补齐32，不缩放，sqrt(cls×obj)，阈值.50，NMS .30→裁正→NMS .30；SCRFD-10G BN KPS左上1280、RGB归一化、逐轴逆映射，阈值.30，近重复IoU≥.85/面积比≥.85/中心差≤最小边.05；F7按A/B各自分数顺序、仅坐标完全相同去重。原实验函数提取及SHA见provenance.json。

QR V2 imgsz640、batch1、CPU FP32、class0、IoU NMS .70、max_det300、非agnostic、half=False；先conf .001后工作点筛选≥.025。对外confidence=None、corners=[]、geometry=bbox_fallback，source/sources保留。原函数签名和编号语义保持，corners变化的最小兼容说明在API.md，不修改C。

三个模型实际SHA与网络检查见models/manifest.json和model_inventory.json。SCRFD来源为历史操作者的官方buffalo_l声明，原zip无SHA凭证，不能独立认证下载来源。F4/QR V2由本地冻结工件提供，尚无公开获取地址；保管人应按manifest受控交付。权重独立放在暂存根private_models/，不属于公开A。许可详见models/README.md：SCRFD非商业研究、YuNet代码/权重/数据分别审查、YOLO AGPL/Enterprise和ZVZ学术声明待团队发布审核。

## 实测结果

自动化：单元 **17通过，0失败，0错误**；真实端到端6场景；缓存3脸+3QR回归6项；独立安装、模型检查、最小Python、CLI和9核心签名13项均PASS。合计按报告项计数 **42 PASS / 0 FAIL**，其中每种方法/选择的内部断言不重复算独立测试。不是全量性能评价。

|场景|实际候选face/qr|预期与实际|
|---|---|---|
|face.png|1/0|PASS：C JSON/原图不变/Mask外不变/PNG；selected F001|
|qr.png|0/5|PASS：C JSON/原图不变/Mask外不变/PNG；overlap correctly rejected|
|mixed.png|1/3|PASS：C JSON/原图不变/Mask外不变/PNG；selected F001|
|multi_small_edge_occluded.png|2/5|PASS：C JSON/原图不变/Mask外不变/PNG；selected F001|
|blank.png|0/0|PASS：C JSON/原图不变/Mask外不变/PNG；empty|
|exif.jpg|0/5|PASS：C JSON/原图不变/Mask外不变/PNG；overlap correctly rejected|

EXIF校正900×640通过；旋转后合成脸漏检属于明确模型局限，未把它记成检测成功。多目标含小码/边缘/遮挡输入均实际推理，但候选数不是GT召回。所有处理采用真实候选。all/partial/none、solid/mosaic/blur生成PNG；基础重叠部分选择拒绝，扩张避开未选中区域。17单元覆盖EXIF、损坏图片、缺失/损坏权重、无效参数、Mask边缘和重叠、输入输出冲突、非破坏编号、四角/矩形降级。真实序列化C_display通过，未调用C业务系统。

缓存回归：face三张3/6/629框，浮点最大差0；QR三张1/2/1框，公开bbox相同，内部raw/score容差1e−3。对照历史缓存的真实图片只在内存读取，不纳入交付包。缓存24图665GT有限扩张比较如下：

|扩张px|GT平均覆盖|≥95% GT比例|完整GT比例|遮盖像素|总像素加权遮盖比例|
|---:|---:|---:|---:|---:|---:|
|0|82.4280%|56.2406%|47.2180%|903319|4.3494%|
|4|90.2320%|86.4662%|84.8120%|1157577|5.5736%|
|8|93.7156%|91.5789%|90.9774%|1437686|6.9223%|

GT光栅覆盖不是检测Recall；默认仍4px。完整dev历史IoU Recall86.34%与连续完整覆盖14.22%分别报告，不用扩张冒充召回提升。真实前向范围及原始时长在cache_regression.json/e2e.json；本次多任务运行时长不作为独占硬件基准。

## 安装验证与修复回归

Python3.13.2独立venv，system-site-packages=false，PyPI实际安装固定直接版本，最终全量锁见requirements.lock.txt。pip check退出0，模型结构检查、最小Python调用、独立CLI退出0。此次CPU torch2.11.0+cpu；正式模块未支持GPU，GPU未验收。初轮发现合成样例OpenCV写中文路径失败及Ultralytics配置父目录缺失，已修复并重跑；初轮失败日志保留暂存根，不纳入PASS证据。最后单元扩充至17重新通过。模型静态输出形状声明与动态1280的ORT警告保留并说明，实际解码shape验证和缓存一致性通过，未改权重。

## 剩余事项与公开边界

1. C需正式联调并确认sources条目/geometry附加字段；现有C数据契约允许bbox降级，本次最小Python数据映射已通过。没有无法继续本地实现的契约阻塞。
2. 模型保管人按hash提供F4/QR权重；SCRFD由合法研究用户从官方取得。无公开地址时不能声称一键完全自动部署。团队需审查整体AGPL条件、数据授权和模型再分发；未放行权重公开。
3. Recall不足、旋转合成脸/全幅QR漏检和QR误报仍存在；不做身份识别、内容解码或自动隐私保证。
4. 本次不训练、不全量推理、不更改历史实验/划分/权重、不更改B/C。原API与核心历史代码8项SHA检查保持不变；没有执行Git提交/推送/PR/远程写入。

## 交付目录与精确文件清单

暂存根：`PhotoGuard_A/delivery_20261217/`。公开候选为其中 `A/`；四份待提交版本为 `pending/docs/deliverables/week-1..4/A.md`（相对于暂存根）。

完整目录树见 [DELIVERY_TREE.txt](DELIVERY_TREE.txt)；未来拟提交精确文件列表见 [PUBLIC_FILES.txt](PUBLIC_FILES.txt)，相对团队仓库根；对应完整SHA清单见PUBLIC_SHA256.json。四份原始需求文本不变，只在本地pending版本填写路径/状态，未触碰团队仓库。

不应提交：暂存根 `.venv/`、`private_models/`、`runtime/`、`wheelhouse/`、调试日志/打包脚本；A/outputs/、__pycache__/、*.pyc、*.pt/*.pth/*.onnx、*.sqlite、数据集、真实原图、私人照片、可解码隐私QR、大量预测、训练中间文件。公开examples只含原创合成材料。打包检查见PUBLIC_AUDIT.json；文件清单不包含上述排除内容。
