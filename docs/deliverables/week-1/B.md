# B 模块交付需求（第 1 周）

| 需求提出方 | 交付内容 | 具体要求 | 预计交付时间 | 实际文件路径 | 状态 |
| --- | --- | --- | --- | --- | --- |
| C | OCR 与规则源码 | 跑通 OCR 和规则，优先手机号和邮箱 | 待确认 | B/photoguard_b/ | 已提供，待 C 验收 |
| C | 正式接口 | 确认输入、区域几何与坐标、识别内容、类别、命中原因，参照 C 的暂定格式讨论 | 待确认 | B/B_API.md；B/docs/C_HANDOFF.md | B 侧已确认，待 C 联调 |
| C | 模型与依赖 | 实测模型、获取方式、来源及许可、依赖版本和安装步骤 | 待实测确认 | B/models-manifest.json；B/tools/prepare_models.py；B/requirements-b-lock.txt | 本地模型已校验；新装/3.13 待复核 |
| C | 测试材料 | 虚构敏感文字、普通文字负例及已知错误 | 待确认 | B/examples/；B/docs/C_HANDOFF.md | 已提供虚构样例及已知限制 |

2026-12-17 补充交付：`B/API.md`、`B/contracts/display.schema.json`、`B/contracts/fixtures/`、`B/examples/mock_for_c.py`。可在不安装 Paddle 的情况下开发，含 5 组成功案例和 3 组模拟错误；生产推理及最终性能仍待联调/复核。
