# GitHub 交付提交状态

2026-12-17（Asia/Shanghai）。目标 https://github.com/luyian2006/photoGuard ，main，范围仅A/**及四份周交付A.md。准备基于最新远程main `55d2ed8fc4fff630baa4ed00ddb3240127d587ed`，来源候选ZIP SHA256 `dd196bd7902c0c88c087e489ada18998d8cf1b0e02dd2cbb437f11a699265e08`；241成员/240个文件SHA及排除自哈希规则已验证。

本地工程验收保持PASS WITH MINOR ISSUES：19项单元及API示例、6张合成图回归已通过，原冻结证据保留；本次最终交付仅核查文件、哈希、链接和Git差异，不新增实验或推理。九项矩阵见[A_FINAL_DELIVERY_ACCEPTANCE.md](A_FINAL_DELIVERY_ACCEPTANCE.md)及[A_LIGHTWEIGHT_REVISION.md](A_LIGHTWEIGHT_REVISION.md)。C正式联调/接收尚未确认。

## 公开推送阻塞

截至本地提交准备，目标main未发现根许可证文件，未取得团队整体代码许可决定或Ultralytics Enterprise凭证。候选自身的[模型许可说明](../models/README.md)及[第三方说明](THIRD_PARTY_NOTICES.md)明确保留YOLO AGPL整体发布条件待确认；上游[官方许可](https://www.ultralytics.com/license)说明AGPL开源/Enterprise两条路径。需要团队确认所选许可路径、成员代码授权及其覆盖范围，不能仅由本次A交付擅自替B/C或整个仓库选择许可证。

所有权重、原数据集、真实照片、虚拟环境、训练缓存均排除；SCRFD的研究许可及F4/QR V2权重获取限制继续如实保留，不在本次请求中要求批准上传权重。仍待模型保管人受控提供确切SHA权重，原ZIP并无这些权重。本地来源清单是完整性凭据，不冒称独立来源认证。

依据用户“如有公开发布授权阻塞，先完成本地提交”的要求，交付保留在本地main提交，未执行push，也不提供尚不存在的远程新提交链接。确认上述源码发布许可后需重新fetch最新main，检查并发更新；只做正常快进push，不强推，不覆盖团队提交。

## 目录

```text
A/
  README.md / API.md / requirements.txt / requirements.lock.txt
  algorithms/ / demo.py
  models/            # 来源、许可、SHA；不含权重
  examples/         # 原创合成样例与冻结expected
  tests/ / tools/
  docs/             # 验收、实验、历史统计图、revision证据和清单
docs/deliverables/week-1/A.md
docs/deliverables/week-2/A.md
docs/deliverables/week-3/A.md
docs/deliverables/week-4/A.md
```

四份周清单保留最新main中的原始需求、提出方、时间字段，实际文件列使用可解析相对链接。状态区分A本地完成、C未确认和公开推送未完成。清单的提交/推送状态以Git结果为准，不冒称已远程交付。
