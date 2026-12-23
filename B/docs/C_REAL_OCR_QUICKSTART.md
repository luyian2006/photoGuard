# C 使用 B 真实 OCR

当前接入以[集成契约](../INTEGRATION.md)为准。下文有关 HTTP 和文字遮挡待联调的描述为历史记录。

本目录已包含可调用的 PaddleOCR 识别、敏感文字规则和 C 展示适配器，不必只使用 mock。模型权重不提交到仓库。学号规则默认关闭。

在仓库 `B` 目录下，Windows CPU 环境：

```powershell
conda create -n photoguard_b python=3.11 -y
conda activate photoguard_b
python -m pip install -r requirements-b-lock.txt
python tools/prepare_models.py --download
python examples/integrate.py
```

下载需要网络，文件依据 `models-manifest.json` 校验。离线安装可用 `python tools/prepare_models.py --source-dir <模型目录>`。依赖锁为已验证环境快照，尚未验证全新机器安装。示例处理合成图片 `examples/email.png`，结果写到 `outputs/integration-smoke/c-display.json`。

在服务或独立工作进程中初始化一次：

```python
from photoguard_b.ocr import TextDetector
from photoguard_b.c_adapter import to_c_display

detector = TextDetector()
regions = detector.detect(original_bgr)
display = to_c_display(regions, original_bgr.shape[1], original_bgr.shape[0])
```

输入是 EXIF 校正后的原尺寸 uint8 BGR 图像。原始 `regions` 包含文字、四角点、置信度及规则命中；适配器默认只返回敏感候选。一次推理的区域与同一图片和结果版本绑定。并发安全尚未验证，应串行调用或隔离工作进程，避免阻塞异步事件循环。识别失败应显示错误，不能当成无候选；无候选也不能证明没有隐私。

无需 Paddle 的 mock：`python examples/mock_for_c.py --case candidate`。字段与错误约定见 [API.md](../API.md)、[B_API.md](../B_API.md) 和 [C_HANDOFF.md](C_HANDOFF.md)。

真实 OCR 到 C 的 HTTP/异步任务、文本 mask 与最终脱敏导出尚未完成，需继续联调。包内真实 OCR 示例在现有 Windows Python 3.11 环境使用本地模型验证成功：3 个文字区域、1 个敏感候选；相关规则、mock 和适配器测试 9 项通过。
