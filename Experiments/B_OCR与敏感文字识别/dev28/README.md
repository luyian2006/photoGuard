# 合成开发页

images 目录内 28 张 PNG 与 labels.json 按路径和 SHA-256 关联，predictions 中的同名 JSON 记录各候选框和首次进入的档位。037 为分格号码，039 为姓名及日期语境，040 和 041 为混排表单与错位字段。评分对象是 174 处敏感字迹和 386 处保留字迹。

从 Experiments/B_OCR与敏感文字识别 目录执行 python verify.py。评分器逐点检查标注内的字迹掩膜，按候选并集复算四档覆盖，自动对照 056/dev28_summary.json。[数据字段与计分说明](../README.md)
