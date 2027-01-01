# 文字模块功能测试

从分支根目录进入 PhotoGuard/B，使用 B 的 Python 环境运行 python -B -X utf8 -m unittest discover -s ../../Experiments/B_OCR与敏感文字识别/tests -v。测试使用 Python unittest、NumPy、Pillow 及项目依赖，采用合成输入或模拟推理结果。无需启动 C 工作台。

- 输入与接口。test_service、test_c_adapter、test_runtime 检查图片解码、输出字段和服务配置。
- 敏感字段。test_context、test_extended_rules、test_fields、test_forms、test_form_context、test_prose 和 test_enhanced 覆盖表单布局、编号与正文语境。
- 候选边界。test_inline、test_local_mask、test_review_geometry、test_scoped 检查行内值、局部遮罩、扩框与提名限制。
- 配置与分档。test_d045 分开检查默认 049D 的范围与边距选项，以及 045D、044D、017 的回退路径。test_strength049 以四条合成证据检查新增编号与累计数量，并覆盖空图片。

测试共 61 项。功能断言用于发现代码回归，真实样本统计见 [实验目录](../README.md)。
