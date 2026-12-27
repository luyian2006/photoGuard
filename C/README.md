# PhotoGuard 网页工作台

在本机选择照片，标出人脸、二维码和敏感文字，复核后导出脱敏 PNG。

| 你想做什么 | 从这里开始 |
| --- | --- |
| 第一次看前端效果 | 按下面的快速预览步骤启动 |
| 已经打开网页，想处理照片 | [用户使用说明](docs/user-guide.md) |
| 安装人脸、二维码和 OCR 检测，或排查启动失败 | [本机部署与验收手册](docs/integration-runbook.md) |
| 查看已知漏检与测试范围 | [第三周验收记录](docs/acceptance/2026-12-25.md) |

## 快速预览

安装 Git 和 Python 3.13。首次使用时克隆完整仓库，已有代码则直接打开仓库根目录。执行后面的命令前，确认当前目录能同时看到 `A`、`B` 和 `C`。即使只看网页，启动时也需要读取 A 的基础代码和模型清单。

```shell
git clone https://github.com/luyian2006/photoGuard.git
cd photoGuard
```

### Windows PowerShell

首次创建环境并安装网页依赖。

```powershell
py -3.13 -m venv C/.venv
C/.venv/Scripts/python.exe -m pip install -r C/requirements.txt
```

以后每次启动只执行下面一行。

```powershell
C/.venv/Scripts/python.exe -m uvicorn C.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

### macOS / Linux

首次执行全部三行，以后只需最后一行。此路径供参考，本轮在 Windows 上验证。

```bash
python3.13 -m venv C/.venv
C/.venv/bin/python -m pip install -r C/requirements.txt
C/.venv/bin/python -m uvicorn C.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

## 验证网页

1. 保持终端运行，在同一台电脑的浏览器里打开 [PhotoGuard](http://127.0.0.1:8000/)。直接打开 HTML 文件无法加载接口。
2. 在默认访客证上点击「全选」，再点击一个框取消选择。检查列表和已选数量是否同步。
3. 选择「纯色遮挡」，点击「生成模拟结果」，检查预览，再点击「下载 PNG」。
4. 在启动终端按 `Ctrl+C` 停止服务。电脑重启后需重新启动。端口被占用时把命令和网址中的 `8000` 一起改为 `8010`。

默认示例使用预设框，不需要下载 OCR 模型。主分支已随附 B 的 PP-OCRv5 模型和 009 分类器，默认启用 D045，另需安装多语言 NER 依赖和权重。要自动检测自己的照片，请继续阅读[本机部署与验收手册](docs/integration-runbook.md)。`127.0.0.1` 始终指向当前设备，队友需要在自己的电脑上启动服务。
