# 实验登记表

所有实验必须写入 `OCR_Privacy_B/experiments/runs/<唯一ID>/`，目录名不可复用。报告必须记录输入哈希、模型/代码版本、失败项和限制。

| ID | 状态 | 输入 | 目的 | 结论 |
|---|---|---|---|---|
| `p0_dev_joint_003` | 完成 | reviewed_complete_002 dev32 | 联合 OCR 口径 | 501/639，78.40%；旧分析不变 |
| `p1b_dev_smoke_003` | 完成 | synthetic_001_phone | 五变体 runner 连通性 | 10/10 成功；不是泛化结论 |
| `worker_xfund_001` | 完成 | xfund_zh_val_1 | worker 大页连通性 | raw 成功136框；不是消融结论 |
| `dev_audit_001` | 完成 | reviewed_complete_002 dev32 | 错误证据与裁剪 | 270 条，agent 已审查 |
| `dev_visual_corrections_002` | 完成 | reviewed_complete_002 dev32 | 明确标签/转写衍生版 | 46 字段修正；源数据不变 |
| `dev_audit_corrected_002` | 完成 | dev_visual_corrections_002 | 候选规则同真值比较 | candidate-dev2 对照 |
| `student_context_dev_001` | 完成 | dev_visual_corrections_002 | 上下文学号候选 | 5/5 合成学号命中，0 FP；不能外推跨学校 |
| `funsd_pressure_001` | 完成 | FUNSD official testing | 复杂表单压力测试 | F1 72.01%，联合42.89% |
| `sroie_pressure_001` | 完成 | SROIE third-party mirror | 密集票据压力测试 | F1 82.88%，联合37.38% |
| `funsd_rec_mobile_server_001` | 完成 | 32 个 FUNSD word crops | mobile/server 识别配对 | server 29/32，mobile 27/32 |
| `complex_benchmarks_summary_001` | 完成 | 上述实验 | 汇总报告 | 仅探索，不是隐私榜单 |
| `funsd_fullpage_rec_compare_001` | 完成（2 超时） | FUNSD 相同8图 | mobile det 固定，整图比较 mobile/server rec | 全集 42.89% vs 22.48%（server 2 超时）；共同成功6图 39.62% vs 41.04%，非完整 server 对照 |
| `xfund_zh_new6_001` | 完成 | XFUND 中文 val 旧池之外6图 | OCR 与局部字段探索 | 定位 F1 82.22%，联合 65.88%；非隐私准确率 |
| `zh_semantic_002` | 开发验证 | 中文 train 149 页，复核 11 页 | CNN 投票与地址条件 | [五类 F1 65.31%](../experiments/semantic/README.md) |

## 复现实验规则

1. 先读取 `STATUS.md` 和本文，再检查 `git status`。
2. 确认输入目录和 snapshot `valid=true`，校验全量哈希。
3. 新建唯一 runs 子目录；不得覆盖旧目录或生产数据。
4. 先做小规模 smoke，再扩大；失败图保留，不能只汇报成功样本。
5. 报告同时给出严格 CER、定位、联合 OCR 和限制；规则覆盖扩展单独标注。
