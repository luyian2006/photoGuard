# 文字进程的 Python 兼容性

PhotoGuard 使用独立的 OCR 工作进程。Python 3.13 运行视觉检测和网页服务，Python 3.12 或 3.11 运行文字服务。完整安装和启动命令见 [项目说明](../../README.md)。

## 依赖隔离

PaddleX 3.8.0 限制 NumPy 版本低于 2.4，视觉分支固定为 2.4.0。两套环境还分别使用不同的 ONNX Runtime 和 OpenCV 发行包。安装器对两个解释器读取同一份 [requirements.txt](../../requirements.txt)，通过 Python 版本标记选择对应依赖。

## 进程连接

启动器默认把 C/outputs/b-env 的解释器路径传给 C。已有独立文字环境时，可以在启动前设置 PHOTOGUARD_B_PYTHON。C/text_bridge.py 按需启动子进程，在本机传递图像和候选，进程退出时释放模型。详细的回退和验收步骤见 [本机部署与验收](../../C/docs/integration-runbook.md)。
