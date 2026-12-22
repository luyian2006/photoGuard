# B：OCR 与敏感文字候选

[中文隐私分类实验](experiments/semantic/README.md) 已完成 149 页弱监督训练，11 页开发评估五类 F1 65.31%。实验模块独立运行，C 默认接口仍使用规则 v2。下文未训练的描述指 OCR 主模型或早期阶段。

当前阶段：63 张图片已完成人工复核并生成本地冻结基线；后续按 [NEXT_PHASE.md](docs/NEXT_PHASE.md) 推进评估工具、规则覆盖与分行/曲线实验。已发布 C v1 接口保持兼容，标注数据与报告原文继续留本地，未训练模型。下方历史日期不代表当前仍在等待标注。

**C 先行开发入口（2026-12-17）：[API.md](API.md) → [接口素材](contracts/README.md)。** 已提供无需 Paddle 的 Python mock、5 组成功场景/3 组错误场景、JSON Schema 与配套 SVG。直接 `python B/examples/mock_for_c.py --case candidate`（仓库根目录），不访问人工标注或加载模型。

不影响 C 契约的独立实验工具见 [EXPERIMENT_RUNNER.md](docs/EXPERIMENT_RUNNER.md)：`ocr_ablation.py` 对显式图片比较 raw/gray/CLAHE/Otsu，输出到新目录；不会写 `final/data`。

本目录是交付给 C 的运行代码、接口和联调样例。独立实验标注工具及人工标注继续放在 `../../OCR_Privacy_B/final/`。

2026-12-15 文档入口：[实验设计（仅设计，未执行）](docs/EXPERIMENT_DESIGN.md) · [新 agent 交接](../../OCR_Privacy_B/docs/AGENT_HANDOFF.md) · [流程与文件结构](../../OCR_Privacy_B/docs/WORKFLOW_STRUCTURE.md)。后两个链接依赖当前本地目录布局，单独克隆团队仓库时需由实验工作区提供。

## 当前可复现运行

已在 Windows CPU、Python 3.11.18 环境验证 PaddlePaddle 3.3.1、PaddleOCR/PaddleX 3.8.0。当前工作区可直接运行：

```powershell
cd D:\Homework\CV\photoGuard\B
$bPython = 'D:\Homework\CV\OCR_Privacy_B\.conda\envs\photoguard_b\python.exe'
& $bPython tools/prepare_models.py
& $bPython -m unittest discover -s tests -v
& $bPython examples/integrate.py
```

最后一步实际执行 OCR，写出 `outputs/integration-smoke/c-display.json`。此目录默认忽略，不将 OCR 原文写到终端日志。

## 新机器安装

```powershell
conda create -n photoguard_b python=3.11 -y
conda activate photoguard_b
python -m pip install -r requirements-b-lock.txt
python tools/prepare_models.py --download
python examples/integrate.py
```

锁定文件为已运行环境导出快照；本轮未完成全新安装复核。如下载源无法解析锁定版本，保留错误输出后核查包源，不擅自用最新版本替代。模型也可离线获取：`python tools/prepare_models.py --source-dir <包含两个模型子目录的路径>`。模型约 22 MB，当前本地副本已就绪，不提交二进制到 Git；获取脚本按 `models-manifest.json` 的 SHA256 校验。远程 main 更新导致哈希变化时会停止，需复核版本后更新清单。

模型来自 PaddlePaddle 官方 PP-OCRv5 mobile 检测/识别模型，来源 URL 逐文件记录在清单中；模型卡声明 Apache-2.0，卡片随模型一同保存。Python 包许可分别遵循上游包的许可。样例 `email.png` 为本项目程序生成的虚构邮件场景，不含真实个人资料。

## C 联调入口

```python
from photoguard_b.ocr import TextDetector
from photoguard_b.c_adapter import to_c_display

detector = TextDetector()  # 服务/工作进程中初始化一次
regions = detector.detect(original_bgr)
display = to_c_display(regions, original_bgr.shape[1], original_bgr.shape[0])
```

`original_bgr` 是 A/C 已校正 EXIF 方向的原尺寸 uint8 BGR 数组。B 返回全部文字；展示适配默认只保留有 `hits` 的区域，编号和坐标不变。无命中时列表为空，不能解释为已证明图片无隐私。详细原始接口见 [B_API.md](B_API.md)，展示衔接见 [C_HANDOFF.md](docs/C_HANDOFF.md)。

完整 Python 3.13 切换尚未通过验收，当前保留 3.11，依据见 [PYTHON_COMPATIBILITY.md](docs/PYTHON_COMPATIBILITY.md)。
