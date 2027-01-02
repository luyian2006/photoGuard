# 公开交付候选包轻量修正

2026-12-17，Asia/Shanghai。本轮仅修正文档示例、验收输出管理、公开链接和打包清单。结论保持 **PASS WITH MINOR ISSUES（本地交付）**；C 正式联调、接收及公开发布许可仍待团队确认，没有提交、推送或修改 B/C。

## 六项修正与验证

1. `A/API.md` 的 Python 代码块改为读取存在的 `examples/mixed.png`，使用 `parse_selection("all", regions)`，输出到带随机编号的 `outputs/api_example_*/`。验证直接提取该 Markdown 代码块执行，避免示例与测试各写一份。成功生成 preview、mask、redacted 三份PNG。
2. `tools/acceptance.py` 每次在 `outputs/acceptance/<UTC时间戳_随机编号>/` 新建 `cases/`、`evidence/` 和 `environment.freeze.txt`；`tools/check_models.py` 在 `outputs/check_models/<UTC时间戳_随机编号>/` 保存结构清单。实际运行两个工具并比较冻结材料前后SHA，原 `examples/expected/`、`docs/evidence/`、`requirements.lock.txt` 均保持不变。新增两个输出目录管理测试。
3. 从原始本地12份历史报告重建公开归档，恢复26处损坏的公开URL。每条URL逐字对照原文保留；本轮没有宣称重新核验网页在线可用性。清理规则增加URL边界，继续移除本机绝对路径；只引用已交付统计图，不引入真实照片。原始本地报告、实验数值、权重与算法源文件未改。
4. `PUBLIC_SHA256.json` 按未来仓库路径纳入四份 `docs/deliverables/week-1..4/A.md`，对应本地 `pending/` 文件。清单自身 `A/docs/PUBLIC_SHA256.json` **不参与自哈希**；ZIP中其余每个文件均须有哈希，四份待提交文档保持未提交/C未确认状态。
5. README及API已明确：`preview.png` 包含未脱敏原图内容，仅供本地审核；最终分享应仅使用经过人工核查的 `redacted.png`。
6. 实跑19项单元测试、修复后的API代码块、模型结构校验、六张合成图片端到端验收；新六场景Region、候选数量和图像坐标元数据与冻结 `examples/expected/` 精确一致。未执行训练、历史数据集推理或全量评价。

机器可读证据及本轮日志在 [revision/verification.json](revision/verification.json)、[单元日志](revision/unit.log)、[模型校验日志](revision/models.log) 和 [API示例日志](revision/api_example.log)。冻结证据继续保存在 `docs/evidence/`；本轮新运行结果保留本地outputs，未放入候选ZIP。原始端到端及历史缓存证据无需重新生成或覆盖。

## 九项交付要求复核

|周次/项|交付证据|本轮结论|
|---|---|---|
|Week 1 / 1 冻结接口|API.md；docs/frozen/API.original.md；修复代码块实跑|本地PASS，原冻结API存档不变|
|Week 1 / 2 源码与CLI|algorithms/；demo.py；19项单元及六场景回归|本地PASS，算法/模型/阈值不变|
|Week 1 / 3 模型来源、许可、依赖|models/README.md；manifest.json；requirements.lock.txt；结构校验|本地PASS，公开发布许可待确认|
|Week 1 / 4 最小调用|API.md修复代码块；examples/minimal.py|本地PASS，修复后的示例已执行|
|Week 1 / 5 测试及共享合成样例|tests/；examples/；docs/evidence/；docs/revision/|本地PASS，冻结样例预期未覆盖|
|Week 2 / 6 联调运行材料|API.md；examples/expected/mixed/detections.json及C_display.json|本地PASS，C正式联调/接收未确认|
|Week 2 / 7 选择、Mask、脱敏与PNG|examples/expected/；本轮outputs/acceptance/新运行|本地PASS，全选/部分/不选与三种脱敏均实跑|
|Week 3 / 8 模型验证与失败案例|EXPERIMENT_AND_INTEGRATION_REPORT.md；history/；既有缓存回归和合成漏检案例|本地PASS，仅恢复链接，保留真实限制|
|Week 4 / 9 安装和独立答辩演示|README.md；models/README.md；既有安装/CLI证据和本轮最小调用|本地PASS，无新增依赖或未验证GPU承诺|

公开文件、哈希和目录清单已重新生成；候选ZIP严格按公开清单打包，排除outputs、权重、虚拟环境、缓存及真实照片。完整ZIP成员、全部文件SHA及四份A.md哈希由暂存根的 `rebuild_public.py` 实际校验，结果在暂存根 `FINAL_PACKAGE_AUDIT.json`。
