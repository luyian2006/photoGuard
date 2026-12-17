# C 模块交付需求（第 2 周）

由 A、B 填写对 C 的交付需求。

| 需求提出方 | 交付内容 | 具体要求 | 预计交付时间 | 实际文件路径 | 状态 |
| --- | --- | --- | --- | --- | --- |
|  |  |  |  |  |  |
| B | 文字检测展示与选择 | 参考 B/API.md 和 B/contracts；使用不透明 T 编号关联列表/原坐标框；支持多选/取消/切图清空；保留原始 corners 供后续遮挡 | 可先开发，联调日期待确认 | B/contracts/fixtures/；B/examples/mock_for_c.py | B 模拟素材已提供，待 C 接入 |
| B | 空结果与错误状态 | ordinary/no_text 与 INVALID_IMAGE/MODEL_UNAVAILABLE/OCR_FAILED 分开处理；错误不得显示为检测无隐私 | 可先开发，联调日期待确认 | B/API.md；B/contracts/fixtures/index.json | 待 C 实现与验收 |
| B | 真实 OCR/文字脱敏联调 | 统一 EXIF 后坐标、后台串行 OCR、同图同结果版本选择、文字 mask；避免直接假定 A 的 face/qr 入口支持 text | 实际联调时，日期待确认 | B/B_API.md；B/docs/PYTHON_COMPATIBILITY.md | 尚未端到端验收 |
