# PhotoGuard · 计算机视觉课程项目

PhotoGuard 面向日常照片分享场景，在本机定位人脸、二维码与敏感文字。用户可复核候选、手动补框，选择纯色遮挡、马赛克或模糊并导出 PNG。

## 项目导航

|内容|说明|
|---|---|
|[实验报告 PDF](PhotoGuard_计算机视觉课程项目实验报告.pdf)|三人合稿，含系统设计、实验设置、结果分析、贡献及参考文献|
|[PhotoGuard](PhotoGuard/README.md)|完整保留 [main 的 0c6fff8 快照](https://github.com/luyian2006/photoGuard/tree/0c6fff8c27e717644f6af31d94caf9843cfc7fbf)，包括 A 视觉检测、B 文字识别和 C 网页工作台|
|[Experiments](Experiments/)|[A 人脸与二维码检测及脱敏](Experiments/A_人脸与二维码检测及脱敏/)（预留）、[B OCR 与敏感文字识别](Experiments/B_OCR与敏感文字识别/README.md)、[C 系统集成与交互验证](Experiments/C_系统集成与交互验证/)（预留）|

## 运行原型

先进入 PhotoGuard 目录。项目内部说明中的仓库根目录均对应本分支的 PhotoGuard 目录。按 [工作台说明](PhotoGuard/C/README.md) 配置基础环境并启动网页。真实检测需要按 [联调手册](PhotoGuard/C/docs/integration-runbook.md) 配置视觉权重、独立文字环境及多语言模型。

## 复核 B 模块实验

从本分支根目录执行以下命令。建议使用 Python 3.11 或 3.12。六项离线检查只依赖标准库，使用合成开发页、冻结预测和去标识化计数复算报告数据。

~~~shell
python -B -X utf8 Experiments/B_OCR与敏感文字识别/check_all.py
~~~

功能回归另需安装 [B 环境依赖](PhotoGuard/B/requirements-b-lock.txt)。在本分支根目录执行以下命令，工作目录切换后可直接导入项目代码。

~~~shell
cd PhotoGuard/B
python -B -X utf8 -m unittest discover -s ../../Experiments/B_OCR与敏感文字识别/tests -v
~~~

实验方法与计分范围见 [B 实验索引](Experiments/B_OCR与敏感文字识别/README.md)，功能测试范围见 [测试说明](Experiments/B_OCR与敏感文字识别/tests/README.md)。
