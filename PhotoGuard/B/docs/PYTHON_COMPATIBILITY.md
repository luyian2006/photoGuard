# Python 3.13 迁移评估（2026-12-13）

决定：当前 B 实验及交付的已验证运行环境继续使用 Python 3.11.18；不原地升级或删除环境。3.13 可以作为候选联调环境，但目前不能声称已验证。

## 已获得的证据

- PyPI 元数据列出 `paddlepaddle-3.3.1-cp313-cp313-win_amd64.whl`，说明核心运行时有 Windows CPython 3.13 包。
- PaddleOCR 3.8.0 的元数据声明 Python >=3.9，分发为 py3-none-any wheel。这不代表所有传递依赖和原生扩展均可用。
- 对当前完整 lock 执行跨平台 `pip install --dry-run --ignore-installed --only-binary=:all: --python-version 3.13 --platform win_amd64 ...`，未能完整解析：第一处报告 aiohappyeyeballs==2.7.1 无匹配版本。检查期间同时存在包源超时/连接重置，因此不把这一条错误归因于 Python 3.13 不支持，也不把它当作旧锁文件已经成功迁移。
- 后续 PyPI JSON 请求确认 aiohappyeyeballs 2.7.1 实际存在 Python >=3.10 的 universal wheel，进一步说明上述解析失败不能作为版本不兼容结论。两次元数据请求的成功/失败记录见 `python313-package-check.json`。
- 未创建/安装 Python 3.13 环境，未在 3.13 上实际运行 OCR；完整依赖解析、原生扩展加载和推理结果一致性都未验收。
- Python 3.11 当前环境已经通过 pip check、模型加载、真实中文/邮箱 OCR、数据完整性与单元测试。

## 推荐衔接方式

优先在独立的新环境尝试统一运行 A/B/C：先完整解析依赖，再跑导入、真实 OCR、C HTTP 和 EXIF/坐标一致性测试。通过后切换启动配置，旧环境留作回退。不要直接将当前 cp311 环境重命名为 3.13，也不要复用其二进制包。

若 C 必须先保留 3.13，可让 B 的 3.11 工作进程负责 OCR，通过经过版本化的本地任务/服务传递结果。当前仓库仅完成纯 Python 展示适配和独立 CLI，没有实现跨进程服务，不能当作现成功能。另一可评估方案是让 C 的 FastAPI 代码在共同的 3.11 环境运行，但 C 锁定依赖也必须重新验收。

当前最小联调用既有 3.11 解释器运行 B；环境升级不应阻塞接口、样例和前端业务开发。
