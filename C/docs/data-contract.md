# PhotoGuard C2 数据接口约定

当前接入以[集成契约](../../B/INTEGRATION.md)为准。下文有关 HTTP 和文字遮挡待联调的描述为历史记录。

2026-12-17：B 已提供 [API 交付入口](../../B/API.md) 和 [契约测试素材](../../B/contracts/README.md)，含 text 展示 JSON Schema、配套 SVG、无模型 Python mock 与成功/失败案例。沿用本文 `{image,detections}` 格式，C 可先读取 fixture 推进开发。错误码为模拟映射建议，尚无新增生产 HTTP 路由；schema 只验证 B text 子集。

本文整理 A 模块冻结版 `API.md` 中的检测结果，以及 C 模块拟用于 Web 展示的数据格式。2026-12-13 B 已提供原始接口和展示适配器；以下记录 B 侧确认的映射，真实 C HTTP 联调仍待验收。

## 已确认 · A 模块原始 `Region`

A 的人脸检测和二维码检测函数返回 Python `list[Region]`，其中每个 `Region` 为字典。`read_image()` 读取图像并校正 EXIF 方向，输出形状为 `(H, W, 3)` 的 `uint8` BGR 数组。检测坐标以方向校正后的原尺寸图像为参考，单位为像素。

| 字段 | Python 类型或约束 | 适用范围 | 含义 |
| --- | --- | --- | --- |
| `category` | `str`，取值 `face` 或 `qr` | 共用 | 目标类别。 |
| `bbox` | 四个 `int` 构成的序列 | 共用 | `[x1, y1, x2, y2)`。`x1`、`y1` 为包含的左、上边界，`x2`、`y2` 为排除的右、下边界，宽高分别为 `x2 - x1` 和 `y2 - y1`。 |
| `confidence` | 人脸为 `float`，二维码为 `None` | 共用 | 人脸检测分数。二维码无置信度值。 |
| `id` | `str` | 调用 `assign_ids` 后 | 编号形如 `F001`、`Q001`。原始检测函数无此字段，`assign_ids` 按位置排序并返回新字典列表。编号作用域为当前图片。 |
| `corners` | 四个浮点坐标角点，按环绕顺序排列 | 二维码 | 四个角点均使用校正后的原图坐标。绘制时按收到的顺序连接并闭合。 |
| `source` | `str`，取值 `full_image` 或 `local_crop` | 二维码 | 检测来源，对应整图或局部裁剪。 |
| `sources` | `list`，条目结构待确认 | 二维码 | 来源及其原图 `window` 的列表。 |

A 的二维码检测结果经过去重，核心函数仅定位二维码，二维码内容不在数据契约中。上述字段及语义以冻结版 `API.md` 为准。

## C 侧展示格式

以下 JSON 字段名和组织方式是 C2 的 C 侧设计。每份展示数据对应一张照片。`image.width` 和 `image.height` 为校正后原尺寸图像的正整数像素宽高，`detections` 为检测项数组，可为空。预览图应与检测使用同一方向，前端按实际图像绘制区域的缩放和偏移转换坐标，使预览框与照片对齐。

| 检测项字段 | JSON 类型 | C 侧用途 |
| --- | --- | --- |
| `id` | string | 在列表中显示编号，在同一张照片内关联列表项和预览框。 |
| `category` | string | A 检测项沿用 `face`、`qr`，列表分别显示“人脸”“二维码”。 |
| `bbox` | 四个整数的 array | 通用边界框。用于绘制人脸矩形框，也是二维码预览的降级数据。沿用 A 的坐标语义。 |
| `confidence` | number 或 null | 人脸列表展示检测分数，二维码为 `null`，省略分数展示。 |
| `corners` | 四个 `[x, y]` 数值对组成的 array，可省略 | 二维码预览优先使用。前端按数组顺序连接四点，并将末点连回首点。角点缺失或无法组成有效四边形时用 `bbox` 绘制矩形。 |

C 后端设计使用 A 的 `assign_ids` 为尚未编号的结果添加编号，人脸使用前缀 `F`，二维码使用 `Q`。后端保留原始 `Region` 数据，并生成独立的 JSON 展示对象。生成展示对象时保持原图坐标和二维码角点顺序，将 Python `None` 序列化为 JSON `null`，并在角点缺失或无效时省略展示对象的 `corners`，保留 `bbox`。原始数据中的 `source`、`sources` 按原值保留，`sources` 暂不解析，两个字段均不进入前端展示对象。

## B 模块文字检测展示映射（B 侧已确认）

原始结果见 [B_API.md](../../B/B_API.md)，适配器为 `B/photoguard_b/c_adapter.py` 的 `to_c_display()`，详细衔接见 [C_HANDOFF.md](../../B/docs/C_HANDOFF.md)。B 返回全部 OCR 区域，适配器默认只展示规则命中候选；保留原始结果供选择与遮挡适配使用。

| 字段 | JSON 类型 | C 侧用途 |
| --- | --- | --- |
| `id` | string | 保留 B 的 T0001 等编号；限当前图片当前推理结果，不跨推理关联。 |
| `category` | string，固定 `text` | 显示“文字”。 |
| `bbox` | 四个整数的 array | EXIF 校正后原尺寸像素，左上原点，半开区间 [x1,y1,x2,y2)。 |
| `text` | string | OCR 原文，用于用户确认；不写入普通运行日志。 |
| `detectionType` | string 或 null | hits 类别转中文、去重并以顿号连接；无命中 null。机器类别有 phone/email/student_id/person_name/address/id_number/bank_account/other_sensitive。 |
| `matchReason` | string 或 null | hits.reason 去重并以分号连接；无命中 null。 |

B 的输入是方向校正后原尺寸 uint8 BGR 数组，原始结果包含四角 corners。当前展示适配保留 bbox；倾斜文字 mask 需另行适配，不能假定 A 的 face/qr 入口支持 text。普通文字展示可显式设置 sensitive_only=False。学号规则默认关闭，等待团队确认格式。

## 待确认事项

- **A 模块 `sources`**。条目的字段名称、类型，以及原图 `window` 的表示和边界格式。当前按原值保留，C2 暂不追问。
- **C 实际集成**。验收 B 展示映射、同图同方向坐标对齐、普通/敏感区域展示策略，以及文字 mask 的选择与脱敏。
- **共同运行环境**。C 文档使用 Python 3.13，B 当前实测为 3.11；迁移状态见 [兼容性报告](../../B/docs/PYTHON_COMPATIBILITY.md)。
