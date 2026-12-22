# 中文表单隐私分类第二轮

本地训练使用 [XFUND v1.0 中文 train](https://github.com/doc-analysis/XFUND/releases/tag/v1.0) 149 页标注，CC BY-NC-SA 4.0。fetch.py 按 Range 取回 GitHub 资产 37851724，4674754 字节。本地 SHA256 为 582e00c93d83dfd6f676d934750fc24a73cde81a5060080c06bbdd1f47433224。训练与验证共 199 个唯一 uid，未排除模板相似。只用标注中的文字、框和关系，无需训练图片。

训练沿用第一轮字符 CNN 和左侧、上方邻框，20 轮，种子 42、43、44。10228 框含 695 个弱标注正例，按姓名、手机、地址、邮箱、证件顺序为 222、167、163、43、100。自动标签会出错。冻结池 reviewed_complete_002 中的 11 张中文表单使用已有 OCR 输出和原复核类别，在五类内按类别做 IoU ≥ 0.5 贪心一对一匹配，微平均。学号、账户等未计分。未训练 OCR。

|方案|命中 / 59|误报|精确率|召回率|F1|
|---|---:|---:|---:|---:|---:|
|默认 v2|20|7|74.07%|33.90%|46.51%|
|实验 dev3|21|2|91.30%|35.59%|51.22%|
|39 页旧模型两票|29|8|78.38%|49.15%|60.42%|
|149 页新模型两票|32|9|78.05%|54.24%|64.00%|
|新模型三票|30|6|83.33%|50.85%|63.16%|
|新模型两票加地址条件|32|7|82.05%|54.24%|65.31%|

所有投票方案均保留 dev3 命中。同类别每个模型最高分达到 0.9 才投票，分数未经校准。地址附加条件采用现有地址内容校验，仅过滤模型新增项。该调整使用了本批误报信息，属于开发结果，需新页面复验。40 张合成图同口径 36/36，零误报。旧合成图模板有限。geometry 给每个框赋全部五类，只用于检查有框可匹配的字段数 54/59，其精确率与 F1 无应用意义。

## 本地复现

在仓库 B 目录使用 PowerShell。PyTorch 环境实测 2.5.1，评估使用 B 的 NumPy 和 OpenCV 环境。将 XFUND 官方 zh.train.json 和 zh.val.json 放入 outputs/semantic。训练不需要图片。模型权重、训练数据、实验快照均另存本地。

```powershell
foreach ($seed in 42,43,44) {
    python experiments/semantic/train.py $seed
}
python experiments/semantic/suggest.py outputs/regions.json
```

输入 JSON 的 regions 为同一页的 OCR 区域列表，每项至少有 id、text、bbox。输出保留 dev3 类别，补充两票且通过地址条件的候选，仅作实验。训练为每个种子新建目录，重跑可通过 PG_SEMANTIC_DIR 指定另一份输入和输出目录。

复验需另备带 annotations 和 predictions 同名 JSON 的本地冻结快照。将 PG_SNAPSHOT_DATA 设为快照 data 目录的绝对路径。下例先用 PyTorch 生成投票，再用 B 环境比较。没有快照时可单独训练和推理，无法复现上表。39 页旧模型仅作历史对照。

```powershell
python experiments/semantic/ensemble.py outputs/semantic outputs/semantic/new.json
python experiments/semantic/compare.py outputs/semantic/new.json
```

完整归档和模型实验记录仅保存在本地。原实验依赖特定目录布局，此版已改为可配置路径。
