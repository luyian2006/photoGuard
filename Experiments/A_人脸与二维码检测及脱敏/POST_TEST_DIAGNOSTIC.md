# 已有事后诊断：人脸最终可靠性筛选

外部测试后的诊断，未构成新独立测试。本次没有补采中间轨迹、运行新推理或修改阈值。

完整UFDD400的A0已有缓存复算为TP235/FP120/FN397，与正式结果一致。仅两张按小脸漏检较多选取的故障图有中间轨迹（25 GT），其余398张缺失；全400图A1–A3保留N/A，不填0或沿用A0。

| 两图同候选池 | TP | FP | FN | 含义 |
| --- | --- | --- | --- | --- |
| A0 | 2 | 2 | 23 | 正式最终gate |
| A1 | 15 | 31 | 10 | 仅关闭最终gate |
| A2 | 11 | 5 | 14 | 单组预先固定放宽规则 |
| A3 | 11 | 5 | 14 | 仅小预测框加入A2通道 |

共用A0实际生成的候选池，不全局关闭同时控制gamma救援的reliable_face。IoU≥0.50、Mask expand=4，定义见[协议](local/experiments/face_reliability_ablation/protocol.json)与[策略源码](local/experiments/face_reliability_ablation/policies.py)。

两图有13个GT被最终gate筛除，但案例选择有偏，不能向400图外推收益或认定全体漏检主因。A1带来较大误报负担，A2/A3未经独立验证，不作为部署推荐。

保留[完整400图与两图CSV/JSON](local/experiments/face_reliability_ablation/results/)、[统计图](local/experiments/face_reliability_ablation/figures/)和[原结果未修改凭证](local/experiments/face_reliability_ablation/analysis_receipt.json)。真实照片、坐标轨迹及NPZ未上传。
