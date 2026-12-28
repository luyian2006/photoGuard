# B 文字检测接口 v1

## 在主分支启用 D045

主分支自带 [009 分类器与 PP-OCRv5 模型](pretrained/README.md)。按 [C 联调手册](../C/docs/integration-runbook.md) 安装依赖、校验模型并从 C 启动整个项目。

C 通过 OCR 子进程或同进程调用 `photoguard_b.runtime.configured_service()`。更改配置后重启 C 工作台。

- 默认使用随仓库提供的 009 分类器。可用 PHOTOGUARD_B_LINEAR_MODEL 指向其他本地 JSON 权重。显式设置 PHOTOGUARD_B_CONTEXT=v2 可切回原有规则。直接构造 `TextService()` 也保留该行为。
- 模式 7 默认使用 `PHOTOGUARD_B_PROFILE=045D`，可选 `044D`、`035D` 或 `017`。回退 017 时可用 `--base-only` 仅核验基础模型。D045 在 017 基础上补充多语言人名、日期、地址、分格数字与验证码，并根据姓氏频率和上下文过滤弱候选。相邻单字与姓名标签附近的值仍可能入选。合并候选有独立 ID，不一定能找到单个同 ID 的 OCR 行。模式 6 可回退到 016。模式 0–5 分别保留线性分类、上下文、表单、字段、局部遮挡和表单上下文逻辑。
- 已指定的模型缺失或内容无效时，检查 C 的 `text_detection` 状态和模型路径。OCR 失败不能视为图片没有隐私。

## 检测与导出

主分支网页上传图片后点击「本机检测」。C 以已校正方向的图像执行 A 和 B 检测。文字结果按 ID 关联原始证据。选择候选后通过 `POST /api/redact` 导出 PNG。

在 B 目录中也可直接调用以下接口。

```python
from photoguard_b.runtime import configured_service

service = configured_service()
result = service.detect_bgr(original_bgr)
display = result["display"]
raw_regions = result["regions"]
```

已有 uint8 BGR 数组时使用 `service.detect_bgr(image)`。原始 regions 保留整行坐标和 OCR 原文。display 中的 text 仍为整行，bbox 是实际遮挡的半开矩形。017 增强句中姓名和地址识别。单一命中且方向、置信度、字符间隙满足要求时才尝试句中缩框，局部复识结果需一致且得分至少 0.96，否则保留上一层选区。导出前仍需检查漏检和边界，必要时手动补框。

## 验证

启动 C 工作台后，按 [C 联调手册的验收步骤](../C/docs/integration-runbook.md#5-分层验收) 检查真实文字检测和 PNG 导出。
