# B 运行模型

从仓库根目录执行 `python B/tools/prepare_models.py` 可离线核验 [文件清单](../models-manifest.json)。检测、识别和分类在本机运行。Python 依赖需另行安装，参见[联调手册](../../C/docs/integration-runbook.md)。

- [文字检测](PP-OCRv5_mobile_det/README.md) 和 [文字识别](PP-OCRv5_mobile_rec/README.md) 来自 PaddlePaddle，保留上游模型卡、配置和推理文件。两套模型均标注 [Apache 2.0](LICENSE-PaddleOCR)。上游 Git LFS 配置不参与推理，未随模型复制。
- linear-009.json.gz 为 PhotoGuard 的线性分类器，包含姓名与地址系数、偏置和地址 IDF。训练使用 XFUND 中文训练表单、Resume NER 训练集的字符特征及 CheezOne 合成中文地址。分发版将特征名替换为 UTF-8 字符串的 SHA-256 摘要，保留系数精度。摘要用于特征查找，短字符串仍可枚举，不能据此保证匿名性。
- 默认采用 017 规则和局部复识。可通过 [配置入口](../INTEGRATION.md) 使用自定义权重或回退。请人工检查漏检与遮挡边界。
