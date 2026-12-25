# A 模块 Python 接口（冻结版）

**2026-12-25 当前实现：** 原函数签名和 Region 主字段保持兼容，策略为 `geometry-union-v3`。人脸原始 `detect_rows` 保留 .50/.30 输出；对外 `detect_faces` 另加完整框优先合并、按来源的质量门槛、小框多方向证据和暗光候选 gamma 确认。二维码使用原 YOLO V2 权重，加有界窗口、CLAHE、整图四方向以及可独立新增目标的 OpenCV 结构补检。遮挡框在合并后补偿缺边并加边距，可能扩大脱敏面积。全部坐标仍属于原尺寸，`confidence=None`、`corners=[]`、`geometry=bbox_fallback` 保持。`sources` 的 `source` 仍使用 `full_image` 或 `local_crop`；新增来源字段和 `coverage_compensation` 只供诊断。详见 [本轮说明](docs/C_FEEDBACK_FIX_20261225.md)。以下冻结数值是历史行为。

**当前旋转检测更新：** `detect_faces(image, model_path, *, rotations=(0,90,180,270))` 默认串行补检四个顺时针方向；输出框始终映射至 EXIF 校正原图，各条 detector_sources 新增 rotation_degrees。`rotations=(0,)` 可只跑一个方向；`detect_rows` 保留单方向原始输出。二维码采用 `geometry-union-v2`，diagnostics 新增 structural_anchor_boxes，仅作为几何合并证据，不解码内容、不独立新增检测目标。默认 OpenCV / PyTorch 线程为 1（可用 PHOTOGUARD_CPU_THREADS=1..4 设置），单核绑定和最低优先级须通过 tools.low_cpu 启动。旧冻结性能指标不适用于此更新。详见 [旋转修复说明](docs/ROTATION_SUPPORT.md)。

**2026-12-18 对外检测更新：** 下述函数签名不变，`detect_faces` 与 `detect_qr_codes` 现返回经 `geometry-union-v1` 合并后的区域。历史冻结数值不再代表此后处理版本；底层 `detect_rows` 仍保留原始候选。合并区域的 `bbox` 为组内外包框，新增 `merged_candidates` 表示组内候选数（单个候选可省略，按 1 解释）；人脸保留首个来源的 confidence，并汇总 detector_sources。`run` 新增 postprocessing 字段，二维码 diagnostics 新增合并前后计数。详见 [规则和复测](docs/DEDUPLICATION.md)。

从项目根目录导入 `algorithms`；其他模块可将本目录作为导入根，不依赖CLI或新建pipeline。
核心函数不访问网络、不解码二维码。以下是已实现接口，不是规划。

## 数据约定

输入图片为 `numpy.ndarray`，形状 `(H,W,3)`、`uint8`、BGR；统一先通过
`read_image()` 完成EXIF方向校正。全部坐标属于校正后的原尺寸图像，单位为像素。
Mask为 `(H,W)` 的 `uint8`，仅0与255。不要传归一化浮点图、RGB图或检测预览图。

检测Region为字典：`category` 为 `face` 或 `qr`；`bbox` 为整数 `[x1,y1,x2,y2)`；
`confidence` 为人脸浮点分数或二维码的 `None`。二维码额外有 `corners`（有可靠四角时四个浮点角点；本版YOLO无透视四角，返回空列表明确降级）、`source`（full_image/local_crop）、`sources`（来源及原图window列表）。
原始检测函数不分配ID，调用 `assign_ids` 后增加 `id`。

## 函数契约

| 模块 / 函数 | 参数 | 返回值与副作用 |
|---|---|---|
| image_io.read_image(path) | str/Path本地图片 | 新BGR数组；读取并校正方向，不修改文件 |
| image_io.save_image(path,bgr) | PNG输出路径、BGR数组 | None；新编码图片，不复制原始EXIF/GPS |
| image_io.save_mask(path,mask) | PNG路径、二值数组 | None；保存单通道Mask |
| face_detector.detect_faces(image,model_path) | BGR原图、YuNet路径 | list[Region]，无目标为[]；F7 原始 .50/.30 后按来源过滤并合并，默认四方向，CPU；model_path为最终B_F4权重 |
| qr_detector.detect_qr_codes(image,diagnostics=None) | BGR原图，可选空dict | 去重后list[Region]；可选dict原地写入耗时及窗口计数 |
| regions.assign_ids(regions,prefix) | list[Region]，F或Q | 按位置排序的新字典列表，添加F001/Q001；不修改输入字典 |
| demo.parse_selection(value,regions) | 字符串all/none/逗号分隔ID、已编号列表 | 按regions顺序返回唯一ID列表；未知或空ID抛ValueError |
| masks.region_mask(shape,region) | 图像shape、单Region | 裁剪至边界的矩形/多边形二值Mask，无扩张 |
| masks.build_mask(shape,regions,selected_ids,expand=4) | shape、全部已编号Region、所选ID序列、0～100整数像素 | 合并/扩张Mask；未知ID或选中与未选中基础区域相交时ValueError |
| redaction.redact(original,mask,method="solid",strength=60) | 规范化原图、Mask、方法、1～100强度 | 同尺寸新BGR数组；原图不变，Mask外像素完全一致 |
| visualization.draw_regions(image,regions) | BGR原图、已编号列表 | 带框及ID的新BGR预览，不改输入 |
| demo.run(input_path,output_dir=ROOT/"outputs",selection="none",method="solid",strength=60,expand=4) | 路径及上述处理参数；selection=None进入交互 | 返回检测dict；同时打印列表并写5个文件，完整选择记录在run.json |

`run()` 返回dict包含 input、image、detectors、qr_diagnostics、counts、regions；
不直接返回Mask/脱敏数组或selected_ids。需要无文件副作用的调用方应组合核心函数。
输出目录由调用方独立管理，同名文件会被覆盖。CLI默认交互，但Python run()默认全不选。
读取失败可能抛OSError，模型/检测问题可能抛cv2.error；调用方应在边界处理异常。
build_mask必须接收全部区域，才能保护未选中区域。不得只把选中区域列表传入。

## 可运行调用示例

在项目根目录通过Python运行以下代码，仅用当前已有接口：

```python
from pathlib import Path
from algorithms.image_io import read_image, save_image, save_mask
from algorithms.face_detector import detect_faces
from algorithms.model_config import model_path
from algorithms.qr_detector import detect_qr_codes
from algorithms.regions import assign_ids
from algorithms.masks import build_mask
from algorithms.redaction import redact
from algorithms.visualization import draw_regions
from demo import parse_selection

root = Path.cwd()
original = read_image(root / "examples/mixed.png")
faces = assign_ids(detect_faces(original, model_path('yunet')), "F")
timing = {}
codes = assign_ids(detect_qr_codes(original, timing), "Q")
regions = faces + codes
selected = parse_selection("all", regions)
mask = build_mask(original.shape, regions, selected, expand=4)
result = redact(original, mask, method="mosaic", strength=60)
from uuid import uuid4
out = root / "outputs" / ("api_example_" + uuid4().hex)
save_image(out / "preview.png", draw_regions(original, regions))
save_mask(out / "mask.png", mask)
save_image(out / "redacted.png", result)
```

切换方法时始终调用 `redact(original, mask, ...)`，不能以旧result为输入。
同张图片不同选择重建Mask；多张图片分别检测、编号。B/C未来只需消费上述Region和数组，
不必改动检测模块。

`preview.png` 包含未脱敏原图内容，仅供本地审核。最终分享应仅使用经过人工核查的 `redacted.png`；检测与脱敏不保证已保护所有隐私区域。

## 最终部署说明与兼容性

原始文件逐字保留在 docs/frozen/API.original.md。函数名、必需参数、参数顺序、默认选择、返回dict键和异常边界保留；源码参数检查在 docs/evidence/standalone.json。

新增模型通过 PHOTOGUARD_YUNET_MODEL / PHOTOGUARD_SCRFD_MODEL / PHOTOGUARD_QR_MODEL 或 models/ 下相对位置配置。detect_faces 的必需 model_path 是最终 B_F4 动态 ONNX；原2023mar权重不满足冻结模型SHA，不会静默接受。模型缺失抛 FileNotFoundError，SHA或加载失败抛 ValueError，推理原生错误仍可能抛出；API核心不自动联网。

人脸 confidence 是该候选首个来源的原模型分数（Python float），detector_sources 另记 A=YuNet、B=SCRFD 及其分数。融合内部 ordinal 不是概率，不作为对外 confidence，两个模型的分数不等价。原始检测无id；assign_ids沿用原位置排序、新字典返回和F001/Q001规则。

二维码 confidence 永远 None，corners=[]，geometry=bbox_fallback；source 为 full_image 或 local_crop，sources 保留原图坐标的 window，并可含 contrast_enhanced、rotation_degrees 或 method。coverage_compensation 记录扩张前的 original_bbox 与覆盖策略。这是矩形降级，并非真实二维码透视四角。对应 C 冻结展示契约允许角点缺失/无效时省略展示corners、以bbox显示；Mask和预览也以整数半开bbox绘制。若未来取得可信四角，仍支持原四点多边形Mask。不会因无四角而丢候选。

原API将corners描述为必有四点，而C契约允许降级；本阶段依据用户明确要求采用空列表+显式geometry的最小调整，不修改C。团队仍需确认sources条目及geometry附加字段；C目前按原值保留sources、不解析。A侧真实序列化测试通过并不代表C已正式联调或接收。
