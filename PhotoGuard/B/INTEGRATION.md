# B 文字检测接口 v1

## 默认配置 D049

项目自带 [009 分类器与 PP-OCRv5 模型](pretrained/README.md)。按 [C 联调手册](../C/docs/integration-runbook.md) 安装依赖、校验模型，然后从 PhotoGuard 目录运行 python run.py。

C 通过 OCR 子进程或同进程调用 `photoguard_b.runtime.configured_service(with_strength=True)`。更改配置后重启 C 工作台。

- 默认使用随仓库提供的 009 分类器。可用 PHOTOGUARD_B_LINEAR_MODEL 指向其他本地 JSON 权重。显式设置 PHOTOGUARD_B_CONTEXT=v2 可切回原有规则。直接构造 `TextService()` 也保留该行为。
- 模式 7 默认使用 `PHOTOGUARD_B_PROFILE=049D`。可切换至 `045D`、`044D`、`035D` 或 `017`，仅使用 017 时可用 `--base-only` 核验基础模型。D049 使用多语言姓名识别、表单字段、编号关联及有限的上下文补选，并收紧独立表头和弱姓氏提名。四档由同一次推理的结果累加候选 ID。合并候选可以有独立 ID。模式 6 可回退到 016，模式 0–5 保留较早的规则组合。
- 已指定的模型缺失或内容无效时，检查 C 的 `text_detection` 状态和模型路径。OCR 失败不能视为图片没有隐私。

## 检测与导出

在网页上传图片后点击「本机检测」。C 以已校正方向的图像执行 A 和 B 检测。文字结果按 ID 关联原始证据。选择候选后通过 `POST /api/redact` 导出 PNG。

在 B 目录中也可直接调用以下接口。

```python
from photoguard_b.runtime import configured_service

service = configured_service()
result = service.detect_bgr(original_bgr)
display = result["display"]
raw_regions = result["regions"]
```

已有 uint8 BGR 数组时使用 `service.detect_bgr(image)`。原始 `regions` 保留整行坐标和 OCR 原文。`display` 保留完整候选，`bbox` 使用半开矩形。C 可为合格的倾斜文字行生成贴合的多边形。明确字段的局部复识验证通过时可缩窄遮挡。四档协议见 [C 数据契约](../C/docs/data-contract.md)。

## 验证

启动 C 工作台后，按 [C 联调手册的验收步骤](../C/docs/integration-runbook.md#5-分层验收) 检查真实文字检测和 PNG 导出。
