# B 运行模型

从 PhotoGuard 目录执行 `python B/tools/prepare_models.py` 可在准备完成后离线核验 [文件清单](../models-manifest.json)。检测、识别和分类在本机运行。完整安装可用 python run.py --setup，参见[联调手册](../../C/docs/integration-runbook.md)。

- [文字检测](PP-OCRv5_mobile_det/README.md) 和 [文字识别](PP-OCRv5_mobile_rec/README.md) 来自 PaddlePaddle，保留上游模型卡、配置和推理文件。两套模型均标注 [Apache 2.0](LICENSE-PaddleOCR)。上游 Git LFS 配置不参与推理，未随模型复制。
- linear-009.json.gz 为 PhotoGuard 的线性分类器，包含姓名与地址系数、偏置和地址 IDF。训练使用 XFUND 中文训练表单、Resume NER 训练集的字符特征及 CheezOne 合成中文地址。分发版将特征名替换为 UTF-8 字符串的 SHA-256 摘要，保留系数精度。摘要用于特征查找，短字符串仍可枚举，不能据此保证匿名性。
- D049 默认采用 017 基础识别及多语言人名、标签和版面补选。可通过 [配置入口](../INTEGRATION.md) 使用自定义权重或回退。请人工检查漏检与遮挡边界。

## D049 多语言 NER 安装

在 PhotoGuard 目录使用 B 环境的 Python 3.11 或 3.12。升级时也需安装新增依赖。

~~~powershell
python -m pip install -r requirements.txt
python B/tools/prepare_models.py --download
~~~

仅准备阶段下载 [Xenova 多语言 BERT NER 固定版本](https://huggingface.co/Xenova/bert-base-multilingual-cased-ner-hrl/tree/263e82c06569c8c2ac46238a7ae5107598934234) 的 config.json、tokenizer.json 和 onnx/model_quantized.onnx，运行时只在本机推理。离线可把这三个文件平铺在同一目录，改用 `--ner-dir 目录`。脚本按 [摘要清单](../photoguard_b/review035/ner.json) 校验并放入 B/pretrained/ner035。仓库不分发该模型，请参考[上游模型卡](https://huggingface.co/Davlan/bert-base-multilingual-cased-ner-hrl)。只使用 017 时设 `PHOTOGUARD_B_PROFILE=017`，模型检查使用 `--base-only`。

## 候选资料来源

- 姓氏表基于 liziqing 及社区的 [Chinese Surnames Dataset](https://github.com/liziqing/chinese-surnames-dataset/tree/77a880c488fb334e5b8d77306d0112a8c57eba87)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。取简繁写法、拆分备选、合并手工表并去重。常用姓层参考[人口统计排名](https://news.cntv.cn/2013/04/14/ARTI1365933310791923.shtml)前百姓，补充繁体与常见写法，复姓单独保护。
- 地名表根据 [@vant/area-data 2.2.0](https://registry.npmjs.org/@vant/area-data/-/area-data-2.2.0.tgz) 提取去重，保留 [MIT 许可](../photoguard_b/review035/VANT_LICENSE.txt)。合成姓名词表使用 Faker 37.4.0，[许可](../photoguard_b/review035/Faker-LICENSE.txt) 随代码保留。
- 字符形态分类器仅保存形态权重。补选模型 hard_model.json.gz 使用合成姓名与普通词等训练样例，发布版只保留偏置、特征摘要及系数，短特征仍有被枚举的可能。图片、逐图识别结果和人工标注均不用于运行。
