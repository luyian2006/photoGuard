# PhotoGuard 网页工作台

C 模块负责接收本机图片、调度视觉与 OCR 检测、显示候选和手绘区域，并把最终选择导出为 PNG。

从 [项目代码目录](../README.md) 执行 `py -3.13 run.py --setup` 完成首次安装。随后双击 Start_PhotoGuard.cmd 或运行 `python run.py`。默认地址为 http://127.0.0.1:8000/ 。直接打开静态 HTML 无法调用后端。

先在访客证示例上练习勾选、取消和导出。示例使用预设框，检查真实推理时请打开自己的授权样图并点击「本机检测」。如文字服务不可用，请检查模型与子进程状态。

[用户使用说明](docs/user-guide.md) · [部署与验收](docs/integration-runbook.md) · [数据契约](docs/data-contract.md)
