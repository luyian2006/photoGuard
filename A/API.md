# A 供 C 使用的检测与遮挡接口

C 工作台的启动与安装见 [C 部署手册](../C/docs/integration-runbook.md)。A 接收 `uint8` BGR 数组，坐标以校正 EXIF 后的原图为准。

| 函数 | 职责 |
| --- | --- |
| `image_io.read_image(path)` | 读取图像并校正 EXIF 方向。 |
| `model_config.model_path(key)` | 查找并校验 `yunet`、`scrfd` 或 `qr` 权重。 |
| `face_detector.detect_faces(image, model_path, *, rotations=(0, 90, 180, 270))` | 生成人脸候选并将坐标映射回原图。 |
| `qr_detector.detect_qr_codes(image, diagnostics=None)` | 定位二维码，输出原图候选区域。 |
| `regions.assign_ids(regions, prefix)` | 生成图内候选编号。 |
| `masks.region_mask(shape, region)` | 为单个人脸或二维码区域生成二值遮罩。 |
| `masks.build_mask(shape, regions, selected_ids, expand=4)` | 对选定区域生成合并遮罩。C 自行处理手动区域和文字选区。 |
| `redaction.redact(original, mask, method="solid", strength=60)` | 返回原尺寸脱敏 BGR 数组，保留遮罩外像素。 |

区域 `bbox` 是 `[left, top, right, bottom)` 整数坐标。二维码有可靠四角时附带 `corners`，其余使用矩形。模型缺失、校验失败或推理失败时，C 负责向用户报告。完整展示和导出语义见 [C 数据契约](../C/docs/data-contract.md)。

[模型与许可](models/README.md) · [第三方声明](docs/THIRD_PARTY_NOTICES.md)
