# PhotoGuard 网页工作台

## 快速预览前端

首次使用请克隆完整仓库。已有仓库的同学切到 main 并更新到最新提交。以下命令均在包含 A、B、C 的仓库根目录运行。默认访客证示例使用模拟检测框，无需下载 OCR 模型或安装 A 的推理依赖。

### Windows PowerShell

首次准备环境（Python 3.13）：

```powershell
py -3.13 -m venv C/.venv
C/.venv/Scripts/python.exe -m pip install -r C/requirements.txt
```

每次启动：

```powershell
C/.venv/Scripts/python.exe -m uvicorn C.main:app --host 127.0.0.1 --port 8000
```

### macOS / Linux

```bash
python3.13 -m venv C/.venv
C/.venv/bin/python -m pip install -r C/requirements.txt
C/.venv/bin/python -m uvicorn C.main:app --host 127.0.0.1 --port 8000
```

## 看看网页效果

1. 保持终端运行，浏览器打开 [http://127.0.0.1:8000/](http://127.0.0.1:8000/)。直接双击 HTML 无法加载接口。
2. 在默认访客证示例上点击「全选」，再点击图中一个框取消选择，观察右侧列表和已选数量。
3. 选择纯色、马赛克或高斯模糊，点击「生成模拟结果」，对照预览并下载 PNG。更换方式后重新生成。
4. 在启动终端按 Ctrl+C 停止。端口被占用时将命令和网址中的 8000 同时改为 8010。

默认示例只演示交互。上传图片后点击「本机检测」或打开 A 样例会调用真实算法。需要完整检测时，按 [A/B 联调手册](docs/integration-runbook.md) 配置推理环境和模型。请仅用获准的测试图片。

[查看第三周验收记录](docs/acceptance/2026-12-25.md)

启用 017 句中姓名、地址和局部遮挡时，请在启动服务前配置本机 009 权重，详见 [B 接入说明](../B/INTEGRATION.md)。未配置权重时沿用 v2 规则。
