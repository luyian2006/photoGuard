# 模型获取、来源与许可核查（2026-12-17）

本次用户明确确认三份冻结权重的公开再分发授权，现将 F4_dynamic.onnx、scrfd_10g.onnx、qr_v2.pt 纳入本目录。用户授权声明不改变上游许可条件；SCRFD仍限非商业研究，YOLO及数据相关条件仍适用。本次未独立取得新的上游授权凭证。下表中“当前不公开/不纳入公开包”为此前冻结审查记录，以本段的本次交付状态为准。

`manifest.json` 给出最终精确字节 SHA256、大小、原本地相对出处。`python -m tools.check_models` 实际核验 SHA、ONNX checker、网络输入输出和 QR 类别；缺失/坏权重会明确失败，不下载、不返回空假结果、不降级。

|用途|获取与来源|许可与发布边界|
|---|---|---|
|YuNet B_F4 dynamic|由模型保管人从冻结 `experiments/face_detection/outputs/evaluation/models/F4_dynamic.onnx` 提供；它是官方 YuNet_n 初始化的动态 ONNX 导出，不是项目原2023mar ONNX。上游训练工程 https://github.com/ShiqiYu/libfacedetection.train ，本地官方初始化历史SHA `9c7c9e14a4d60e57491d77e4d8b0d451bd834f300e05c0dea7fd1f6533817b06`|[Zoo YuNet 模型目录 MIT](https://github.com/opencv/opencv_zoo/blob/main/models/face_detection_yunet/LICENSE)；训练工程 BSD-3-Clause 需保留上游声明；训练数据另有约束。未凭代码许可断言导出权重和数据均可重分发，当前不纳入公开包。|
|SCRFD-10G BN KPS|[官方 buffalo_l.zip](https://github.com/deepinsight/insightface/releases/download/model-zoo/buffalo_l.zip) 中检测文件 `det_10g.onnx`；只取检测模型并核对本清单，不能用识别模型。来源由原操作者声明，原归档未保留，未查到上游发布SHA；本地SHA只能证明一致性，不能独立认证下载来源。|[InsightFace 上游政策](https://github.com/deepinsight/insightface#license)：预训练模型限非商业研究。代码许可不等同权重许可；不公开分发该权重。网络含5点KPS但交付不消费身份特征。|
|YOLOv8n QR V2|模型保管人提供冻结 `experiments/qr_detection/runs/zvz_v8n_hardneg_v2/weights/best.pt`；16轮历史完成凭证的 best SHA 与文件一致。初始V1 SHA `5d61d94e583daa10f62a4e00983fdf84ff7e79647e5330ba778feabf309cfc27`。没有公开下载地址；不得下载通用 yolov8n.pt 冒充。|[Ultralytics 官方许可](https://www.ultralytics.com/license)：AGPL-3.0 或 Enterprise。课程并不自动免除 AGPL 对整体对应源码的要求；团队许可证及训练权重再分发需确认。当前不公开权重。|

训练/评价数据：WIDER 原许可限定非商业研究，UFDD逐图权利尚未放行，未用于本次验收公开示例。ZVZ来自 [ABBY Y barcode benchmark](https://github.com/abbyy/barcode_detection_benchmark)，本地原包 LICENSE 包含 CC BY 4.0 及学术研究前置声明；不得将代码仓库许可代替数据条款。BoofCV留出域授权未放行，不能声称独立测试完成。QR V2采用冻结 ZVZ 训练分区及5个审核困难负样本；由训练得到权重的再分发权利仍需团队确认。没有把真实图片、码内容、数据集或私人照片复制到本包。

安装后配置任意本地路径（无需代码改动）：

```powershell
$env:PHOTOGUARD_YUNET_MODEL = 'D:/approved-models/F4_dynamic.onnx'
$env:PHOTOGUARD_SCRFD_MODEL = 'D:/approved-models/det_10g.onnx'
$env:PHOTOGUARD_QR_MODEL = 'D:/approved-models/qr_v2.pt'
python -m tools.check_models
```

也可按 manifest 的文件名放入 A/models/，由默认相对路径加载。这三份冻结文件已按用户确认的授权纳入提交；其他权重仍不应提交；本次实际结构核验见 `../docs/evidence/model_inventory.json`。只加载受控、SHA验证一致的 `.pt`，避免执行不可信 pickle。
