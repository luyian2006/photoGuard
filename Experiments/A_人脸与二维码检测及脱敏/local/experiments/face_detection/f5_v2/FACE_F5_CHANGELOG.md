# F5 最终修复变更

1. 原始V2所有顶层文件在final_preflight/before归档并记录SHA；原fit/dev与F0–F4未改。
2. f5_data.py：仅Scale更换为矩形全GT上下文crop、受限短轴伸展和跨epoch几何分支轮换，保留Control路径。没有第二次resize、没有额外视图或标签。
3. core.py与experiment_manifest.json：冻结新的几何版本，其他共同超参数及数据SHA保持一致。
4. supervision.py与final_preflight：真实criterion分解、GT/prior/stride/loss/梯度证据、SimOTA冲突追踪与输入逐位对照；不改assigner或训练loss。
5. tests.py：保留旧门禁和全部测试，扩展非方形几何/像素一致性，新增正式监督检查；Preflight开始即撤销旧活动gate，失败不遗留可启动PASS。
6. make_report.py：旧报告函数保留，新的活动入口生成FINAL三份报告与机器验收；旧1447检查继续执行。
7. 训练更新、checkpoint恢复、评价协议及生产代码不改。README更新为最终配置；verify_delivery/final_checks按最终机器门禁核对状态，不硬编码旧FAIL。
