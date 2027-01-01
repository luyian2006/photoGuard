# 四档实验数据字典

history63 与 history038 的 CSV 按标注保存普通或敏感角色、类别、有效像素总数和四档遮挡像素数。档位顺序为 explicit、field、ner、recall。使用相同的候选轮廓，仅改变可见编号集合。

同名前缀的 summary.json 中 totals 对应总计，categories 为分类统计，upgrades 与 gains 描述升档前后的变化。部分对照包含额外的实验分支，工作台使用上述四档。dev28 按合成字迹计分，new_forms 记录 14 张姓名版式，tilted 为倾斜合成邮箱，polygon_delta 记录改用多边形后历史图片上的差异。

在 Experiments/B_OCR与敏感文字识别 目录中执行 python verify.py 复算两批历史图和 dev28，执行 python -X utf8 tables.py 打印报告使用的四档及分类型表格。专项实验仅提供汇总。
