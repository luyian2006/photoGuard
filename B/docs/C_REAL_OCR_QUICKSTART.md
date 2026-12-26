# C 使用 B 真实 OCR

主分支已集成 017，详见[接入说明](../INTEGRATION.md)。

在仓库 `B` 目录下，Windows CPU 环境：

```powershell
conda create -n photoguard_b python=3.11 -y
conda activate photoguard_b
python -m pip install -r requirements-b-lock.txt
python tools/prepare_models.py
python examples/integrate.py
```

模型已随仓库提供，校验可离线执行。初始化示例使用与 C 相同的配置。

```python
from photoguard_b.runtime import configured_service

service = configured_service()
result = service.detect_bgr(original_bgr)
regions, display = result["regions"], result["display"]
```

输入是 EXIF 校正后的原尺寸 uint8 BGR 图像。原始 `regions` 包含文字、四角点、置信度及规则命中；适配器默认只返回敏感候选。一次推理的区域与同一图片和结果版本绑定。并发安全尚未验证，应串行调用或隔离工作进程，避免阻塞异步事件循环。识别失败应显示错误，不能当成无候选；无候选也不能证明没有隐私。

无需 Paddle 的 mock：`python examples/mock_for_c.py --case candidate`。字段与错误约定见 [API.md](../API.md)、[B_API.md](../B_API.md) 和 [C_HANDOFF.md](C_HANDOFF.md)。
