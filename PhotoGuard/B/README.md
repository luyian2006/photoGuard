# PhotoGuard B · 敏感文字

B 提供 OCR、敏感文字候选和展示映射。安装后，在 [PhotoGuard 目录](../README.md) 执行 python run.py 启动整个工作台。C 使用独立 B 环境处理 OCR。安装和运行见 [C 部署手册](../C/docs/integration-runbook.md)。

- [文字集成说明](INTEGRATION.md)记录 D049、四档文字强度和文字状态。
- [原始 Python 接口](B_API.md)及 [展示接口](API.md)记录区域与候选契约。
- [本机模型准备](pretrained/README.md)记录文件校验、NER 下载和离线复用。

B 保留原始 OCR 角点与命中依据。C 管理用户选择和最终脱敏导出。无法检测到候选时，仍需要复核图像文字。
