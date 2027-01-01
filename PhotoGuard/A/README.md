# PhotoGuard A · 人脸与二维码

A 为 C 工作台提供人脸、二维码区域和遮挡算子。安装后，在 [PhotoGuard 目录](../README.md) 执行 python run.py 启动整个工作台。安装 A/C 依赖、校验三份模型和启停见 [C 部署手册](../C/docs/integration-runbook.md)。

- [A Python 接口](API.md)说明区域、坐标和遮挡约定。
- [模型来源与许可](models/README.md)说明权重和校验方式。
- [第三方声明](docs/THIRD_PARTY_NOTICES.md)记录上游和许可。

检测坐标属于校正 EXIF 后的原图。原始结果用于复核，导出前请检查漏检并手动补框。二维码检测仅定位区域，不解析二维码内容。
