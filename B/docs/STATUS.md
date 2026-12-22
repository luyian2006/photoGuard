# PhotoGuard B 当前状态（Canonical）

[中文隐私分类实验](../experiments/semantic/README.md) 已完成 149 页弱监督训练，11 页开发评估五类 F1 65.31%。实验模块独立运行，C 默认接口仍使用规则 v2。下文未训练的描述指 OCR 主模型或早期阶段。

更新时间：2026-12-21。接手、实验和发布判断以本文为准；历史段落保留用于追溯，不覆盖本文结论。

## 范围和保护边界

- 原始生产池、`reviewed_complete_002` 冻结快照和 C v1 接口保持不变。
- `dev_visual_corrections_002` 是 agent 视觉纠错衍生版本，不是独立人工复核快照；它只用于明确记录的本地对照。
- 外部数据、模型权重、OCR 原文和预测只放在 `OCR_Privacy_B/experiments/runs/`，不进团队 Git，不上传。
- `heldout` 已被查看，不称盲测；`unassigned` 只做探索。

## 当前已交付

| 项目 | 当前事实 | 证据 |
|---|---|---|
| 冻结基线 | 63 图、978 区域、0 ignore；旧全池定位 F1 84.77% | `REVIEWED_BASELINE.md` |
| P0 审计 | 270 条 dev 证据已由 agent 查看；不要求用户逐条填写 | `runs/agent_visual_review_completed_001/` |
| 标签衍生版 | 46 字段修正，39 text、7 category；框坐标不变 | `runs/dev_visual_corrections_002/corrections.json` |
| P1A 候选 | candidate-2.2.0-dev3；订单字段、字段标题保护、上下文学号 | `photoguard_b/experimental_rules.py`、`student_context.py` |
| P1B runner | schema v3；完整预测、哈希、失败记录、worker 超时和重启 | `tools/experiment_runner.py`、`ocr_worker.py` |
| 回归 | 28 项 B 测试通过 | `tests/` |
| 复杂数据 | FUNSD 199 张官方归档已校验；SROIE 4 张镜像小样本 | `COMPLEX_DATASETS_AND_MODELS.md` |
| 模型对照 | v5 server_rec 在 32 个 FUNSD 字段裁剪上 29/32，mobile 27/32 | `runs/funsd_rec_mobile_server_001/` |

## 当前基础模型

生产适配器是 PP-OCRv5 mobile det + PP-OCRv5 mobile rec，CPU、4 线程、MKL-DNN 关闭；规则 v2 负责候选分类。没有微调、NER、布局模型或 VLM。复杂场景压力测试显示：FUNSD 8 图定位 F1 72.01%、联合 OCR 42.89%；SROIE 镜像 4 图定位 F1 82.88%、联合 OCR 37.38%。这些不是隐私准确率。

## 当前决策

- 不把外部 OCR/KIE 标签直接当隐私真值。
- 不把真值纠错后的指标变化称为 OCR 改进。
- 不因复杂数据压力测试结果直接替换 mobile；下一步做同图 server det/rec 对照。
- 上下文学号候选可以不依赖统一学校格式，但生产默认仍关闭；真实学校样本只用于后续验证，不阻塞其他开发。
- 规则扩展收益与 OCR 字符收益分开报告。

## 下一步验收顺序

1. 固定复杂数据登记、许可、哈希和模板族，扩大中文真实隐私正例；保持困难负例和实际部署分布分层。
2. 在同一图像、同一真值、同一输出格式上比较 mobile/server det+rec；报告定位、联合 OCR、CER、隐私规则和失败率。
3. 再评估 PP-OCRv6 或布局 SER/RE；不得用官方不同评估集的数字直接横比。
4. 完成书页合行、曲线展开和坐标回映专项后，才讨论 C 兼容扩展。

## 不需要人工阻塞的事项

当前没有必须由用户逐条改字、重画框或导出复核 JSON 的事项。只有在决定启用生产学号规则或确认外部数据发布/授权时，才需要外部输入。

## 整图识别器对照（2026-12-21）

新增 `tools/compare_fullpage_recognizers.py`，在 FUNSD 已登记的相同 8 张英文复杂表单上，固定 mobile det，分别使用 mobile rec 与 server rec；两组重新推理，输入图和标注哈希预校验，输出逐图预测、模型哈希、失败和 worker 事件。实验目录 `OCR_Privacy_B/experiments/runs/funsd_fullpage_rec_compare_001/`；脚本 SHA256 `d2dee179932b044d5cb2fe02c84a9b21c1fc0988a45849c425d059b28d0545e3`。

- 全 8 图：mobile 0 失败，联合 OCR 166/387 = 42.89%；server rec 2 图推理超时（每图 120 秒），失败计入分母后联合 OCR 87/387 = 22.48%。
- 双方均成功的 6 图：mobile 84/212 = 39.62%，server rec 87/212 = 41.04%；匹配框条件 CER 分别 10.53% 和 10.19%。这是条件子集，不代表全量无超时效果。
- 上述 6 图测得逐图端到端中位耗时 mobile 23.39 秒、server rec 87.58 秒；包括 IPC，首次调用包括模型加载，非严格基准。失败图不进入该中位数。
- 非隐私真值，英文标签筛选小样本，检测固定为 mobile，不能代表 server det+rec 完整方案或中文泛化；不据此修改生产默认模型。

本轮回归 28 项通过；生产规则、C 契约、冻结标注和模型均未更改。后续仍需同图 server 检测与识别对照、中文隐私独立真值和真实 B/C 联调。

## XFUND 中文补充探索（2026-12-21）

完整官方中文 val ZIP 已由用户提供：50 图通过 CRC、解码和与标注尺寸匹配，11 张与旧池原始 JPEG 完全一致；本地 SHA256 见 `PhotoGuard_OCR_Local/公开数据_XFUND_zh_v1/核验记录.json`，未取得独立官方哈希。固定剩余图中的 12、16、26、32、38、49 六张，按字段关键词覆盖挑选，非随机或盲测，可能存在模板与预训练重叠。

`xfund_zh_new6_001`：6/6 推理成功，以上游 592 个区域对照，定位 F1 82.22%、匹配框 NFKC CER 6.15%、联合 OCR 390/592 = 65.88%。上游框粒度与转写未独立复核，数值仅为探索性 OCR 压力测试，不是隐私准确率或已验证泛化；结果和原文仅本地。

32 号图像选出 7 个字段值进行 agent 局部视觉核查（不是完整标注、不是独立人工真值）。用最大 IoU 查找相应 OCR 框，7 框与上游文本 NFKC 一致：默认规则命中 4 类字段值，实验候选命中其中 6 个，包含学号；该计数不是全图召回或精确率。剩余一个证件字段 18 位、OCR 与上游一致，但校验位不通过，两种规则均未命中；字段标签提示敏感，不应把校验失败视为安全，需在独立样本上设计并评估字段上下文保守候选及误报。候选仍不替换默认规则。详情 `partial_review_comparison.json`；仅记录区域ID与类别，不含原文。

本轮 28 项测试通过，未修改冻结真值、原模型、C 契约或生产规则。
