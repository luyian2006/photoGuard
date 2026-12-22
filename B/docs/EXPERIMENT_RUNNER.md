# 隔离实验 runner（schema v2）

> 当前权威状态和实验登记见 [STATUS.md](STATUS.md) 与 [EXPERIMENT_INDEX.md](EXPERIMENT_INDEX.md)。本文保留 runner schema 历史和命令细节。

## 当前 schema v3 补充

默认真实OCR运行于独立spawn进程，启动上限 --startup-timeout（默认180秒），每次结果等待 --timeout（默认120秒）。超时/崩溃回收自有worker，后续调用重启；不改生产TextDetector或C入口。失败仍保存空预测并进入评估分母。worker事件/累计加载时间进入报告。

v3计时含IPC；首次调用或故障重启还含懒加载等待，不与v2纯进程内推理时间直接比较。推理等待上限不含启动时间，总墙钟可以超过 --timeout。主进程硬崩溃/断电自动恢复尚未实现。tools/dev_audit.py生成dev规则对照和本地可填写复核页；experimental_rules.py仅为候选，默认OCR不启用。当前21项测试通过。

当前入口 `tools/ocr_ablation.py` 委托给 `tools/experiment_runner.py`。支持显式单图 `--input`，或冻结快照 `--data .../snapshot/data --split dev`；数据集模式启动前校验 snapshot.json 的 valid、完整文件哈希、manifest 和图片关联。不会修改数据、规则默认行为或 C 接口。

默认五组：raw、gray3、clahe3、otsu3（独立灰度 Otsu）、clahe_otsu3。**schema v1 的 otsu3 实际包含 CLAHE；v2 用 clahe_otsu3 对应这一处理链。历史报告保持原样，跨版本必须按处理参数比较，不能仅按名称合并。**

```powershell
$py = 'D:\Homework\CV\OCR_Privacy_B\.conda\envs\photoguard_b\python.exe'
Set-Location D:\Homework\CV\photoGuard\B
& $py tools/ocr_ablation.py --data 'D:\Homework\CV\OCR_Privacy_B\experiments\snapshots\reviewed_complete_002\data' --split dev --ids xfund_zh_val_1 --warmup 1 --repeats 2 --output 'D:\Homework\CV\OCR_Privacy_B\experiments\runs\<新ID>'
```

输出根强制为 experiments/runs 的**全新直接子目录**；拒绝生产数据、快照、runs 本身、嵌套历史目录和已存在目录，解析路径后检查，可拒绝指向禁止位置的链接。每变体/每轮保存完整 Region（corners、bbox、text、confidence、hits、rule_version 等），所有预测绑定原图 SHA256。

- `<变体>/repeats/<轮次>/<image_id>.json`：所有测量轮预测。
- `<变体>/predictions/<image_id>.json`：固定第 0 轮用于评估，禁止择优挑轮；第 0 轮失败也保留失败。
- `report.json`：输入/快照/manifest 哈希、包与 Python 版本、实际导入模块、代码哈希、Git 状态、实际模型目录和模型文件哈希、处理参数、随机种子、顺序、每步耗时和失败。

每图每组默认预热 1 次、测量 3 次；各轮用固定 seed 打乱组顺序。计时分预处理、推理（含现有规则）和二者总和，不含图片解码、模型加载与序列化；模型加载另记。无文字成功是 status=ok/regions=[]；解码、预热或推理异常是 status=failed。模型初始化异常写 fatal_error 后退出；普通实验失败返回非零状态。当前没有子进程超时/崩溃恢复；强制终止可能留下 running 报告，必须视为未完成，不能只评估成功子集。

评估器位于实验侧 final/dataset_tools/analyze_dataset.py，新增 --predictions 指定独立预测目录，--ids 选择与 runner 相同子集：

```powershell
& $py D:\Homework\CV\OCR_Privacy_B\final\dataset_tools\analyze_dataset.py --data 'D:\Homework\CV\OCR_Privacy_B\experiments\snapshots\reviewed_complete_002\data' --labels reviewed --split dev --ids xfund_zh_val_1 --predictions 'D:\Homework\CV\OCR_Privacy_B\experiments\runs\<新ID>\raw\predictions' --output 'D:\Homework\CV\OCR_Privacy_B\experiments\runs\<新评估ID>'
```

独立预测模式强制显式新输出目录、图像哈希和预测状态；缺失/失败图片按空 OCR 评估并计失败，不从分母消失。保留一对一 IoU 与条件 CER，新增 joint_ocr：定位匹配且 NFKC 整框正确数 / 所有非 ignore 真值框。JSON/HTML 分来源展示；失败原因逐图保留。报告和预测包含原文，仅本地使用。

## 历史 schema v1（以下为历史事实，不是当前操作要求）

本目录新增的 `tools/ocr_ablation.py` 用于在用户明确指定的单张图片上比较四种预处理：`raw`、灰度三通道 `gray3`、CLAHE `clahe3` 和 Otsu 阈值化 `otsu3`。它们使用同一个 `TextDetector`、同一模型和同一规则，输出只写到显式指定的新目录；不会读取或写入 `OCR_Privacy_B/final/data`，不会修改接口、标注、清单或 C 页面。

```powershell
$py = 'D:\Homework\CV\OCR_Privacy_B\.conda\envs\photoguard_b\python.exe'
Set-Location D:\Homework\CV\photoGuard\B
& $py tools/ocr_ablation.py --input 'D:\Homework\CV\OCR_Privacy_B\supplemental_scene_v1\images\easyocr_chinese.png' --output 'D:\Homework\CV\OCR_Privacy_B\experiments\runs\ablation_scene_001'
```

`report.json` 记录每种处理的推理耗时、文字框数量、候选数量和识别文本。它只是一张图的诊断，不是准确率；当前没有保存完整 bbox/corners/hits，不能直接传给 analyzer。后续必须先补逐变体完整预测输出，再与独立冻结标签对齐；结果目录必须唯一。识别文本保存在本地报告，不能直接用于公开展示。

runner 不自动选择“最好”的预处理，也不做几何变换，因此四种输出仍使用同一原图坐标。阈值化在彩色/低照度图片上可能损失颜色和细笔画，结果应展示副作用。后续如加入旋转/切片，必须先写坐标回映测试，不要直接改变 B→C 契约。

已完成一个隔离 smoke run：`easyocr_chinese.png` 的输出位于 `D:/Homework/CV/OCR_Privacy_B/experiments/runs/ablation_scene_001/report.json`。原图和灰度均检出 8 框；CLAHE 检出 7 框；Otsu 检出 6 框。四种处理均未产生敏感候选。该结果没有文字真值，只说明预处理会改变框数量和文本内容，不能称为准确率提升；正式比较仍需冻结标注快照。

同目录的 `validate_contract.py` 只用 Python 标准库验证 C display JSON 的字段、图内唯一 ID 和 bbox 越界，弥补 JSON Schema 不表达的跨字段约束：

```powershell
& $py tools/validate_contract.py contracts/fixtures/mixed.display.json
```

它不会验证 `regions` 原始 B schema，也不会替代 C 的完整请求校验。

## 复核完成后的开发状态

63 张图片已有冻结 reviewed 真值，基线已生成。当前可开始开发可评估 runner，具体任务与验收见 [NEXT_PHASE.md](NEXT_PHASE.md)。该文档优先于早期“实验仅设计”的阶段描述。

旧版 `otsu3` 实际为 gray→CLAHE→Otsu，计时不含预处理，无预热、单次固定顺序，不能直接宣称速度改进。旧版路径保护不完整；v2 已补强，见本文顶部。校验器严格拒绝额外字段，比 schema 更严格，只是 fixture 辅助检查，不是完整 JSON Schema 验证器。
