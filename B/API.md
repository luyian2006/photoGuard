# B → C 接口交付入口 v1.0

更新：2026-12-17。本文及 `contracts/` 是 C 可立即使用的本地联调交付；B 继续标注、改进模型/规则，不阻塞 C 开发。[Python 服务与独立集成示例](INTEGRATION.md) 已提供，主分支 C 保留模拟接口。

## 已提供的三个层次

| 层次 | 入口 | 环境/作用 |
|---|---|---|
| 前端展示 JSON | `contracts/fixtures/*.display.json`、`contracts/display.schema.json` | 静态数据即可开发，不安装 Paddle |
| Python 模拟后端 | `from photoguard_b.mock import load_case, MockDetectionError` | 仅标准库；可在 C 的 Python 3.13 进程内使用，3.13 尚未实测 |
| 实际 OCR | `TextDetector.detect(bgr)` → `to_c_display(regions,w,h)` | 当前实测 Python 3.11；原始接口见 [B_API.md](B_API.md) |

```python
# 将仓库 B/ 作为导入根（或由 C 设置一次 sys.path）
from photoguard_b.mock import load_case, MockDetectionError
try:
    result = load_case("candidate")
    display = result["display"]   # 与 C 现有 {image,detections} 格式一致
    raw_regions = result["regions"]  # 后端保留，含 corners/hits 等
except MockDetectionError as exc:
    error_code = exc.code
```

```powershell
# 从仓库根目录运行，无需 Paddle 或真实图片
python B/examples/mock_for_c.py --case candidate
python B/examples/mock_for_c.py --case model_unavailable
```

CLI 成功输出展示 JSON，模拟失败向 stderr 输出错误 JSON 并退出 2。C 可先读取 fixture 替换其 mock 数据来源，或在后端用 load_case 包装成自己选定的 HTTP 返回。现有 `C/main.py` 和网页未被本次交付改写。

## 数据与坐标

`display.schema.json` 只约束 **B 文字展示子集**，不能用它验证包含 face/qr 的完整 C 联合结果。顶层 `{image:{width,height},detections:[...]}` 与 C 现有格式相同，无需新增必填字段。schema 的 v1.0 位于 `$id`，不额外注入响应字段。

- id 是字符串（当前 T0001），C 按不透明 ID 处理，不截取数字、不补零、不跨图片复用。重新推理可能改变 ID。
- bbox 是校正 EXIF 后原尺寸像素，左上原点，整数 `[x1,y1,x2,y2)`。SVG fixture 的 width/height 与测试数据一致。前端按实际显示尺寸与留白换算，选择始终保存原图坐标。
- `text` 为 OCR 原文；`detectionType` 与 `matchReason` 为展示字符串或 null，机器类别以原始 hits 为准。多类命中以顿号显示，不能把展示文字当枚举解析。
- 默认只展示 hits 非空候选；全量浏览使用 `sensitive_only=False`。普通文字无候选与“图片无文字”在默认展示上都可能为空，后端需结合原始 regions 区分。
- 原始 `corners` 用于倾斜文字的后续掩码适配。当前 C 展示 JSON 只含 bbox；不要因预览矩形就丢掉原始四角，也不要直接把 text 传入 A 仅承诺 face/qr 的函数。
- 原始 `confidence` 是字符识别分数，不是敏感概率；空候选不能宣称图片已无隐私。

JSON Schema 不表达 bbox 越界/顺序、图内 ID 唯一等跨字段限制；它们由适配器和联调检查补充。schema 验证不能替代几何校验。

## 样例、状态和接入边界

详见 [contracts/README.md](contracts/README.md)。所有新 fixture 均为手工布局+真实规则输出的虚构样例，配套 SVG 为人工制作演示图，**不是 OCR 推理结果、人工标注或性能证据**。本次没有把生产标注文件交给 C。

实际错误边界：输入非法 ValueError；缺模型 FileNotFoundError；其他推理异常由 C 捕获。mock 错误码是建议的应用层映射，不是 B 已有 HTTP 错误协议：`INVALID_IMAGE`、`MODEL_UNAVAILABLE`、`OCR_FAILED`。失败不能返回成功空数组。C 可自行确定 HTTP 状态/任务重试，但不能在日志记录图像文字原文。

C 管理 image_id/result_version、上传文件和用户选择；每次新图/重新推理清空旧选择，拒绝旧结果 ID。B 不持有会话、不导出最终脱敏图。切换脱敏方式从同一原图重建结果，不能层叠处理旧预览。需要输入解码/尺寸限制、异步执行、任务超时和文字 mask 时由 C/A 边界实现并验收。

## 可先开展与仍待联调

| C 现在可做 | 对应样例/验收 |
|---|---|
| 原尺寸/缩放预览叠框，列表定位，单选多选、取消选择 | candidate / mixed；列表 ID 与框关联、留白对齐 |
| 显示多类别、长原因、倾斜文字预览 | mixed；展示 bbox，原始 corners 后端保留 |
| 姓名标签与内容分别成框 | separate_name；“姓名：”普通，姓名值命中 |
| 区分成功无候选、无文字、错误 | ordinary / no_text / 三个错误案例 |
| 请求中禁用重复操作、失败可重试、切图清空状态 | 由 C 用延迟/重试模拟；fixture 本身不模拟耗时 |
| 文本使用 textContent，避免识别结果被当 HTML 执行 | 普通展示必须转义；不把 text 拼进 innerHTML |

仍待：实际 A/B/C 共同运行环境、真实 OCR 任务、EXIF 归一化、文字 mask、脱敏下载与端到端检查。订单/交易/物流编号虽按新标注政策属潜在敏感，当前规则 v2 尚未覆盖，勿承诺能检出；学号默认关闭。规则会继续迭代，但字段语义保持 v1 兼容；新增字段优先可选，破坏性字段改动需新契约版本与迁移说明。
