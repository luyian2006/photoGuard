# A 模块 Python 接口（冻结版）

从项目根目录导入 `algorithms`；其他模块可将本目录作为导入根，不依赖CLI或新建pipeline。
核心函数不访问网络、不解码二维码。以下是已实现接口，不是规划。

## 数据约定

输入图片为 `numpy.ndarray`，形状 `(H,W,3)`、`uint8`、BGR；统一先通过
`read_image()` 完成EXIF方向校正。全部坐标属于校正后的原尺寸图像，单位为像素。
Mask为 `(H,W)` 的 `uint8`，仅0与255。不要传归一化浮点图、RGB图或检测预览图。

检测Region为字典：`category` 为 `face` 或 `qr`；`bbox` 为整数 `[x1,y1,x2,y2)`；
`confidence` 为人脸浮点分数或二维码的 `None`。二维码额外有 `corners`（四个浮点角点，
环绕顺序）、`source`（full_image/local_crop）、`sources`（来源及原图window列表）。
原始检测函数不分配ID，调用 `assign_ids` 后增加 `id`。

## 函数契约

| 模块 / 函数 | 参数 | 返回值与副作用 |
|---|---|---|
| image_io.read_image(path) | str/Path本地图片 | 新BGR数组；读取并校正方向，不修改文件 |
| image_io.save_image(path,bgr) | PNG输出路径、BGR数组 | None；新编码图片，不复制原始EXIF/GPS |
| image_io.save_mask(path,mask) | PNG路径、二值数组 | None；保存单通道Mask |
| face_detector.detect_faces(image,model_path) | BGR原图、YuNet路径 | list[Region]，无目标为[]；阈值0.8/NMS0.3，CPU |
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
from algorithms.qr_detector import detect_qr_codes
from algorithms.regions import assign_ids
from algorithms.masks import build_mask
from algorithms.redaction import redact
from algorithms.visualization import draw_regions
from demo import parse_selection

root = Path.cwd()
original = read_image(root / "examples/test.jpg")
faces = assign_ids(detect_faces(original, root / "models/face_detection_yunet.onnx"), "F")
timing = {}
codes = assign_ids(detect_qr_codes(original, timing), "Q")
regions = faces + codes
selected = parse_selection("F001,Q001", regions)
mask = build_mask(original.shape, regions, selected, expand=4)
result = redact(original, mask, method="mosaic", strength=60)
out = root / "outputs/api_example"
save_image(out / "preview.png", draw_regions(original, regions))
save_mask(out / "mask.png", mask)
save_image(out / "redacted.png", result)
```

切换方法时始终调用 `redact(original, mask, ...)`，不能以旧result为输入。
同张图片不同选择重建Mask；多张图片分别检测、编号。B/C未来只需消费上述Region和数组，
不必改动检测模块。
