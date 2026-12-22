# 通用学号字段候选（实验）

候选版本 candidate-2.2.0-dev3，在团队B导入根下使用：

```python
from photoguard_b.experimental_rules import apply_region_rules
classified = apply_region_rules(ocr_regions)
# 可选学校额外约束，无须统一学校长度：
classified = apply_region_rules(ocr_regions, student_pattern=r'AB\d+')
```

实验模块student_context接受明确“学号 / Student ID / Student Number / Student No.”字段。同框要求字段分隔符，或标签与值是唯一同行/同列邻接，无中间文本阻挡、无其他字段竞争。候选保存student_id类别、NFKC span、解释和context_region_id，不新增C必填字段，不把OCR confidence当隐私概率。

值允许数字、字母数字、连字符和下划线，至少含一个数字，最长64字符是资源/误匹配保护而非统一学校格式。不纠正O/0，不拼接空格/碎框。纯四位19xx/20xx年份、手机号格式、纯字母、空值、多个token、孤立数字、远距离/歧义关联均不命中。这些限制可能漏掉某些学校的真实学号，需额外样本再调整，不宣称覆盖所有学校。

新增测试覆盖中英文、全角字符与span、短/长/字母数字学号、可选profile、不修改输入、订单/手机/年份、页面上下文泄漏和几何竞争。全套28项通过。

本地对照 student_context_dev_001 基于dev_visual_corrections_002相同真值：student_id v2 TP/FP/FN=0/0/5，候选=5/0/0；其余类别与dev2候选相同。五个正例全部来自合成图，多个还是同模板变体，不能当作独立学校样本或跨学校泛化证据。未重跑OCR、改标签或调heldout。

生产rules.py、TextDetector、C v1维持原行为；当前显式选择实验模块才能启用。学校profile不是通用识别前提，真实脱敏样本是后续验证资料，不要求用户给出不存在的全国统一规则。独立候选验证通过后再考虑默认集成。
