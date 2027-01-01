# PhotoGuard C2 数据接口约定

本文记录 A 检测区域和 B v1 文字候选在 C 中的展示与处理约定。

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

## B v1 · 文字检测展示映射

B 已提供 `TextDetector.detect()` 和 `to_c_display()`。C 保持 B 的原始区域记录，并将命中候选映射为以下前端展示字段。C 根据可靠的斜行 OCR 四角生成展示选区，B 的原始角点、命中详情、置信度和来源保留在后端。

| 展示字段 | JSON 类型 | C 侧用途 |
| --- | --- | --- |
| `id` | string | B 生成的图内编号，例如 `T0001`。 |
| `category` | string | 固定为 `text`。 |
| `bbox` | 四个整数的 array | 校正后原图像素坐标，半开区间 `[x1,y1,x2,y2)`。 |
| `corners` | 3 至 8 个 `[x,y]` 数值对，可省略 | 校正后原图像素坐标，按边界顺序构成凸多边形。出现时用于斜行预览、点选和遮挡，省略时使用 `bbox`。 |
| `text` | string 或 null | OCR 识别原文。 |
| `detectionType` | string 或 null | 命中类别的中文展示字符串，多类以顿号连接。 |
| `matchReason` | string 或 null | 命中原因的展示字符串，多条以分号连接。 |

## 第三周 C 本地服务（A 提交 0caeebe）

- GET `/api/examples/{name}` 仅允许六张随仓样例。POST `/api/detect` 接收 JPG 或 PNG 原文件字节，默认实时检测。仅显式指定 example 查询参数且文件字节与指定样例完全相同时读取对应 run.json。返回原有 image、detections，并附加 source（live 或 replay）和 token。
- A 当前二维码 corners 为空列表时，C 展示省略 corners 并采用 bbox。原始 geometry、source、sources、detector_sources 均保留在后端记录中。人脸分数来自候选的首个检测来源，不作为校准概率。
- D049 的 POST `/api/detect` 可返回 `text_strength`。其中 `levels` 按档位递增，每档包含 `id`、`label`、`addedIds` 和累计 `count`。累计 `addedIds` 得到该档和以下档位的可见文字 ID。工作台默认第 3 档，并使用同一候选的 ID 和几何切换显示。
- POST `/api/redact` 再传同一原文件，X-Detection 请求头携带 token，查询参数 selected 可重复，method 使用 solid、mosaic、blur，strength 范围 1～100。可选的 `text_level` 使用当前检测的档位 ID，传入该档不可见的文字 ID 返回 422。省略档位时可使用全量候选。人脸和二维码由 A 扩张 4 像素，文字由 C 按展示多边形或半开矩形覆盖，返回 PNG。
- 单进程本机部署。限制每次 20 MiB、2400 万像素。原图不写盘。内存保留最近 64 条摘要和区域记录，凭据有效期 15 分钟。图片不匹配或过期返回 409。重叠区域可单选，交集随选中区域处理，非法参数返回 422，缺模型返回 503。模拟接口不变。

## 待确认事项

- **A 模块 `sources`**。条目的字段名称、类型，以及原图 `window` 的表示和边界格式。当前按原值保留，C2 暂不追问。
- **B 模块权重**。PaddleOCR 和分类器随仓库提供，多语言 NER 由 [模型准备脚本](integration-runbook.md#3-安装独立-ocr-环境) 按摘要安装。
- **B 模块规则策略**。普通文字是否进入产品默认展示、学号等规则的项目配置仍需团队确认。

### 本机检测范围

上传照片时，`POST /api/detect` 支持查询参数 `scope`。省略或传 `all` 会检测全部类别。传 `visual` 仅检测人脸和二维码，返回 `text_detection="skipped"`，不返回文字分档。传 `text` 仅检测文字。预设结果参数 `example` 仅支持 `all`。非法范围返回 422。
