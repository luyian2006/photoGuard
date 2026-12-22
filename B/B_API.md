# B 模块 Python 接口（独立实现 v1）

C 开发先看 [API.md](API.md) 与 [contracts/README.md](contracts/README.md)。本文是原始 OCR Python 接口；团队仓库中以 `B/` 为导入根，实验工作区以 `final/` 为导入根。无模型 mock 与真实推理是两个入口。

本模块不导入 A 的 `algorithms`、C 的网页或实验标注工具。只提供 OCR 和敏感文字候选，不执行最终脱敏。

## 输入与模型

在 `final/` 作为导入根时：

```python
from photoguard_b.ocr import TextDetector

detector = TextDetector()  # 初始化一次，复用模型
regions = detector.detect(original_bgr)
```

`original_bgr` 必须是方向已经校正的 `numpy.ndarray`，`uint8`、`H×W×3`、BGR。与 A 的 `read_image()` 返回值一致。独立 CLI 使用 Pillow 校正方向；团队集成时应直接传入 A/C 已归一化的数组，避免重复预处理。

加载项目本地 PP-OCRv5 mobile det/rec；使用 CPU，关闭本机不兼容的 oneDNN (`enable_mkldnn=False`)。未下载模型抛 `FileNotFoundError`，输入不合法抛 `ValueError`；推理异常由调用方边界捕获。模型加载后不需要联网。

## 文字区域

每个结果是字典：

| 字段 | 语义 |
|---|---|
| `id` | `T0001` 等，图内文本区域编号，不跨图关联 |
| `category` | 固定为 `text`；不要直接传入只接受 face/qr 的 A 入口 |
| `bbox` | 整数 `[x1,y1,x2,y2)`，原图坐标、边界裁剪 |
| `corners` | 四个浮点角点，原图坐标，用于 C 文本遮挡适配 |
| `text` | OCR 原文；不要写入普通运行日志 |
| `confidence` | OCR 识别分数，不是隐私概率 |
| `sensitive_type` | 首个规则类别或 `None`；支持 phone/email/student_id/person_name/address/id_number/bank_account/other_sensitive，多类应查看 `hits` |
| `hits` | 全部规则命中，含 `category/reason/span`；span 属于 NFKC 规范化文本 |
| `source` | `paddleocr` |

结果保留普通文字，供标注和错误分析。C 展示敏感候选时可先取 `r['hits']` 非空的区域。模型可能把“标签+号码”识别成一个文字框；默认建议覆盖整个框，不声称精确到号码内每个字符。

无文字返回 `[]`。调用不写文件、不改输入数组。输入缩放由调用方处理时，必须自行把结果映射回统一原尺寸坐标；当前适配器直接接收原图。

## 规则

实验候选已增加不依赖学校统一长度的学号字段识别：显式“学号 / Student ID”字段及唯一同行/同列值即可产生候选，学校正则仅作可选附加校验。使用与验证限制见 [STUDENT_CONTEXT.md](docs/STUDENT_CONTEXT.md)。下述 TextDetector 默认关闭学号是已交付生产v2行为，尚未被候选替换。

```python
from photoguard_b.rules import suggest
hits = suggest("邮箱：demo@example.com")
hits = suggest("学号：2026001234", student_pattern=r"(?<!\d)\d{10}(?!\d)")
```

手机号覆盖大陆 11 位格式、可选 +86/86、空格和横线；邮箱使用常见 ASCII 邮箱格式，不承诺全 RFC 或国际化邮箱。规则先做 NFKC，不通过把 `O` 猜成 `0` 来补偿识别错误。

`TextDetector.detect(bgr, student_pattern=None)` 默认禁用学号规则。配置正则后，同框有“学号”，或同一行左侧近距离有独立学号标签，才产生候选。不使用整页任意上下文，也不合并多行。团队确认学校格式后再配置，不将所有定长数字视为学号。

## A/C 适配边界

遵守 A 的 BGR、方向校正、原图坐标、开区间 bbox；B 不修改 A 的函数。当前 A 文档仅承诺 face/qr，文本候选的 Mask/选择/遮挡由 C 或独立适配层实现和测试。未接入实际 A 代码前，不假定其 Mask 函数支持 `text`。

人工标注 schema 与运行时 Region schema 是两种用途。标注工具的 `polygon`、人工 `category`、`status` 和 `revision` 只用于数据集，不混入最终产品接口。

规则 v2 将 person_name/address/id_number/bank_account/other_sensitive 接入 `hits`、预标注和自动类别评估。姓名、地址依赖字段和值格式，独立字段标签只向右侧同一行近距离内容传递，不是通用实体模型。证件覆盖大陆18位身份证日期和校验位，以及带字段的有限护照格式；银行卡候选需字段及 Luhn，其他账户仅有限字母数字格式；其他敏感文字仅生日／验证码／口令／就诊号等字段。`rule_version` 标记规则版本，`context_region_id` 表示命中独立字段的来源。`manual_only_categories` 保留为空以兼容旧诊断结构。核心返回格式保持兼容，不改 A 接口。
