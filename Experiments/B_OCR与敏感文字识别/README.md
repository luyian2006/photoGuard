# PhotoGuard 文字隐私实验

从项目根目录执行 python -B -X utf8 Experiments/B_OCR与敏感文字识别/check_all.py，一次运行六项复核。脚本使用 Python 标准库，建议 Python 3.11 或 3.12，保留断言。功能回归另见 [B 测试](tests/README.md)。

|问题|证据与复核入口|
|---|---|
|本机识别器与中文字段模型怎样选择|[识别器、CNN、BERT、投票对照](selection/README.md)|
|补选、扩框、四类来源分别贡献了什么|[四组双因素与六十组组合结果](ablation/README.md)|
|人名、日期、字段归属、标签修订和边距调整如何影响结果|[分阶段实验](history/README.md)|
|如何从合成图和预测框检查完整字迹|[28 张开发页](dev28/README.md)|
|实际四档之间如何取舍|[056 统计与分类结果](056/README.md)|

辅助图包括[字段标注](figures/dataset_annotation_samples.png)、[人工补标](figures/multipriv_manual_annotation.png)、[不同标注轮次的迭代趋势](figures/privacy_iteration_trends.png)、[早期分类与双档分析](figures/privacy_category_comparison.png)及[收件表单示例](figures/ocr_privacy_pipeline_example.png)。趋势图各子图的分母不同，使用时按子图分别比较。

## 056 实验数据与复核说明

[独立评分程序](verify.py) 使用 Python 标准库，从脚本所在目录读取资料。其输入是已冻结的预测与标签，不会调用 OCR 或读写原始实验目录。主干 D049 的实现可查 [分档代码](../../PhotoGuard/B/photoguard_b/strength049.py)。

## 合成样例可从预测框复算遮罩

dev28/images 保存 037 的 10 张、039、040、041 各 6 张合成开发页。它们包含分格数字、姓名、日期语境和不同排版，使用虚构值。文件名由实验号和原页序号组成。每张 PNG 与原实验登记的 SHA-256 一致。

- [labels.json](dev28/labels.json) 按相对图片路径和 SHA-256 索引。marks 中 hide 为必遮，keep 为保留，category 为该实验的类别。bbox 使用左上含、右下不含的像素坐标。未定类别不参与评分。
- ink 是框内字迹布尔掩膜按行展开后按高位优先打包的十六进制串，末字节忽略补位。沿用实验 050 的灰度小于 128 及特定分格边线排除规则，直接保留 056 评分时的有效字迹。未保存 OCR 文本。
- predictions 中的同名 JSON 为归档预测，每行对象含 bbox 和首次出现的 level。取 level 不大于目标档位的框并集，交叠像素只计一次。此批无倾斜多边形。可在另一个副本替换预测做对照，原汇总校验仅适用于随包预测。
- 28 张图中必遮 174 处，保留 386 处。四档完整覆盖为 29、113、113、174，普通受遮为 0、39、39、80。开发页只评字迹，不能和历史图整框结果直接排名。

## 历史回归可从覆盖计数复算各项比例

[63 张](056/history63.csv) 有 978 条记录，[038 批](056/history038.csv) 有 2018 条。每行是一处标注的计数，去掉原图、坐标、页码、标注 ID 和文本后重新排序。area 是标注像素总数，其后四列是各档被遮的像素数。等于 area 计完整，等于 0 计全漏，中间值计部分。keep 只要有一个像素被遮即计受遮。由于去除了定位信息，无法据此重建图片、重新匹配框或评估逐图成功率。

056 目录下的六份原始汇总分别记录三批主对照、14 张合成姓名版式、一张倾斜邮箱及多边形变化。explicit、field、ner、recall 依次代表第 1 至 4 档，recall 是档位键名。totals 为总计，categories 为分类计数，upgrades 和 gains 为配对差异。后两组合成专项和多边形仅保留汇总。verify.py 对三批主对照核验分类、完整、部分、全漏、普通受遮及像素总数。历史批次的页数与候选数沿用归档汇总。
