# C 模块交付需求（第 2 周）

由 A、B 填写对 C 的交付需求。

| 需求提出方 | 交付内容 | 具体要求 | 预计交付时间 | 实际文件路径 | 状态 |
| --- | --- | --- | --- | --- | --- |
| B | 文字检测展示与选择 | 参考 B/API.md 和 B/contracts；使用不透明 T 编号关联列表/原坐标框；支持多选/取消/切图清空；保留原始 corners 供后续遮挡 | 可先开发，联调日期待确认 | B/contracts/fixtures/；B/examples/mock_for_c.py | B 模拟素材已提供，待 C 接入 |
| B | 空结果与错误状态 | ordinary/no_text 与 INVALID_IMAGE/MODEL_UNAVAILABLE/OCR_FAILED 分开处理；错误不得显示为检测无隐私 | 可先开发，联调日期待确认 | B/API.md；B/contracts/fixtures/index.json | 待 C 实现与验收 |
| B | 真实 OCR/文字脱敏联调 | 统一 EXIF 后坐标、后台串行 OCR、同图同结果版本选择、文字 mask；避免直接假定 A 的 face/qr 入口支持 text | 实际联调时，日期待确认 | B/B_API.md；B/docs/PYTHON_COMPATIBILITY.md | 尚未端到端验收 |

## C 侧实际验收记录

2026-12-14 在本地 Chrome 验收。以下状态仅覆盖 C 的本地预览和模拟流程，A、B 真实接口及算法联调待完成。

| 功能 | 验收内容 | 实际文件路径 | 状态 |
| --- | --- | --- | --- |
| 本地图片预览 | 选图、替换、清除及用户照片与示例隔离 | `C/web/index.html`、`C/web/app.js` | 本地通过 |
| 模拟区域绘制 | 固定示例图、两个人脸、一个二维码、两处文字及对应编号 | `C/web/visitor-demo.png`、`C/mock/detections.json`、`C/web/app.js` | 模拟通过 |
| 区域选择 | 图片与列表联动、计数、取消和切图重置 | `C/web/app.js`、`C/web/styles.css` | 模拟通过 |
| 参数控制 | 三种方式、强度边界、选区与参数变化后旧结果失效 | `C/web/index.html`、`C/web/app.js` | 模拟通过 |
| 处理与导出 | Canvas 按选区处理、前后对比、1280×960 PNG 与预览一致 | `C/web/app.js`、`C/web/index.html`、`C/web/styles.css` | 模拟通过 |
