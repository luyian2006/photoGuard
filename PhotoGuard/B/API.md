# B 与 C 的文字接口

C 通过 `C/text_bridge.py` 调用 B 的 `configured_service()`。建立运行环境和启动应用见 [C 部署手册](../C/docs/integration-runbook.md)。B 不提供独立网页入口。

- 原始 OCR 行包含 `bbox`、`corners`、`hits`、`confidence` 和文本。`confidence` 为识字分数。
- B 的 `display` 提供图像尺寸与候选 `id`、`bbox`、`text`、`detectionType`、`matchReason`。同一图内通过 ID 关联原始证据和展示；重新检测可以分配新编号。
- 坐标为已完成 EXIF 校正的图像像素。边界采用半开区间 `[left, top, right, bottom)`。缩放和倾斜遮挡由 C 的 [数据契约](../C/docs/data-contract.md) 说明。
- `contracts/display.schema.json` 约束 B 文字展示子集。`contracts/fixtures/` 由 C 的 `/api/mock/text/{name}` 读取，提供无需模型的工作台预览。

[原始 Python 接口](B_API.md) · [C 联调](INTEGRATION.md) · [模型清单和安装](pretrained/README.md)
