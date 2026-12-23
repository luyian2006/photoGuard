# B 文字检测接口 v1

主分支提供 Python 服务、独立工作进程和展示适配器。安装步骤见[真实 OCR 速查](docs/C_REAL_OCR_QUICKSTART.md)。

## 独立集成分支

以下 HTTP、网页和 A 文字掩码扩展仅适用于 [feat/b-integration](https://github.com/luyian2006/photoGuard/tree/feat/b-integration)。主分支的 C 保留模拟接口，A 的掩码入口只支持 face 和 qr。

C 从环境变量 PHOTOGUARD_B_PYTHON 读取 B 解释器的绝对路径，未设置时沿用 C 的解释器。每个 Web 进程按需启动一个独立 B 子进程，串行处理，模型首次使用时加载。建议本地单进程运行。换模型或更新代码后重启服务。

## 稳定边界

POST /api/v1/text/detections 请求体为原始 JPEG 或 PNG 字节，最大 16 MiB、1600 万像素、单帧。成功为 [display v1](contracts/display.schema.json)，仅返回命中的文字候选。响应禁止缓存。没有候选时 detections 为空，仍需用户核对。原图和原始 OCR 不写入业务文件。C 通过图片版本丢弃切图后的旧响应，结果 ID 仅在本次检测内有效。

失败响应包含 error 字符串。400 INVALID_IMAGE，413 IMAGE_TOO_LARGE，503 MODEL_UNAVAILABLE 或 OCR_BUSY，504 OCR_TIMEOUT，502 OCR_FAILED。180 秒超时会结束子进程，下次请求重新启动。此接口仅用于本机检测，导出由浏览器在原图上执行。

## 修改 B 算法

在 B 目录下可以直接调用以下接口。

```python
from photoguard_b.service import TextService

service = TextService()
result = service.detect_for_c("examples/email.png")
display = result["display"]
raw_regions = result["regions"]
```

已有 EXIF 校正后的 uint8 BGR 数组可用 service.detect_bgr(image)。默认启用稳定 OCR 和规则 v2。将新的模型工厂和分类函数通过 TextService(factory=..., classify=...) 注入 worker.py 的服务构造处即可。工厂无参数，返回实现 detect(bgr) 的对象。分类函数接收整页原始区域列表，返回符合 [B 原始契约](B_API.md) 的列表，保留 ID、坐标、原文和置信度，更新 hits、sensitive_type 和 rule_version。实验模型输出需要先经该适配，不能直接返回分类分数或简化列表。新增必填字段或更改坐标语义请另开 v2，维持 v1 兼容。

仅在集成分支中，网页使用原图半开 bbox 选区和 Canvas 导出。Python 端需要多边形遮挡时，向 A 的 build_mask 传入同图全部可选区域及选中 ID，文字使用 raw_regions 中的 corners，避免把文字改成 qr。A 的人脸及二维码检测未接入真实照片按钮。示例页继续读取 /api/mock/detections。

## 验证

打开 B/examples/email.png，点击检测，选择邮箱候选，生成纯色脱敏并下载。检查输出尺寸 1400 × 900，选区外像素不变。清除照片后应回到访客证示例，旧下载失效。改变选择或参数后必须重新生成。

算法开发建议从已集成版本创建独立分支，限于 B 内实现和测试。旧实验分支包含历史交接文件，移植需要的算法模块即可。
