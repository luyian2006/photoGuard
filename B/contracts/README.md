# C 可直接使用的接口素材

契约版本 1.0，2026-12-17。优先读 [API.md](../API.md)，`display.schema.json` 使用 JSON Schema Draft 2020-12，限定 B text 展示项，不包括 A 的 face/qr。

| case | 默认展示结果 | 用途 |
|---|---|---|
| candidate | 1 个邮箱候选 | 列表与图片叠框、选择 |
| mixed | 2 个候选，3 个原始框 | 同框多类、普通框过滤、倾斜四角 |
| separate_name | 仅姓名值候选，2 个原始框 | 独立标签与姓名值；无需人为合框 |
| ordinary | 0 个候选，2 个原始框 | 有文字但未命中；不是识别失败 |
| no_text | 0 个候选、0 个原始框 | 成功识别但未发现文字 |
| invalid_image / model_unavailable / ocr_failed | 抛出模拟异常 | 错误状态、重试；不能伪装成功空结果 |

`fixtures/index.json` 为受控索引；成功案例同时提供 `.display.json`、`.regions.json` 和 SVG 图。SVG 只做 UI 几何演示，浏览器字体可能不同；不要把它交给 OCR 后要求输出与 mock 逐字逐框一致。confidence=0.95 是模拟识别分数，不是性能测量。

规则命中由当前规则生成，因此每次规则改变后 fixture 也可能改变；重建前评估对 C 测试的影响并更新变更记录。生成器只写本 fixtures 目录，不依赖生产数据。当前 fixture 不覆盖未知字段容错、恶意文本或全部输入校验，C 仍应自行做边界测试。

使用方式：C 静态读取 display JSON，预览配套 SVG；后端需要保留 corners/hits 时读取 regions JSON。无需下载模型或读人工标注，Python mock 也不导入 Paddle。当前未接入 C 的真实路由，可由 C 选择接入时机。
