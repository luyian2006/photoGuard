# 第三周 P0 联合验收记录

日期：2026-12-23

## 验收环境

- C：`C/.venv`，FastAPI/Uvicorn，服务地址 `http://127.0.0.1:8010/`
- A：仓库算法与已核验模型
- B：`C/outputs/b-env` 独立 Python 环境，PaddleOCR 3.8.0，B 邮件合成样例
- B 解释器通过 `PHOTOGUARD_B_PYTHON` 或 C 的默认 `C/outputs/b-env` 路径发现

## 结果

| 检查 | 结果 |
| --- | --- |
| `/health` | 通过，返回 `status: ok` |
| `/api/mock/detections` | 通过，固定模拟数据结构保持兼容 |
| C 自动化回归 | 通过，10/10 项测试通过 |
| A/B 实时检测 | 通过，B 邮件样例返回 A 的二维码和 B 的敏感文字候选 |
| 文字区域选择 | 通过，返回 `Txxxx` 区域并可进入选择状态 |
| 文字脱敏导出 | 通过，选中候选后返回 PNG |
| 导出尺寸 | 通过，1400 × 900，与输入图片一致 |
| 未选区保护 | 通过，选区外像素逐项比较保持不变 |
| 服务清理 | 通过，检测 token 可删除，OCR 子进程随 C 生命周期关闭 |

端到端复现命令：

```powershell
$env:PHOTOGUARD_C_URL = "http://127.0.0.1:8010"
C/.venv/Scripts/python.exe -B C/tests/e2e_local.py
```

## 验收边界

本轮使用仓库中的虚构邮件样例完成联合链路检查，没有使用真实个人照片，也没有据此估算 A/B 的准确率。20～30 张获准场景照片的人工复核仍待后续完成。B 模型清单中 `.gitattributes` 的远程哈希异常需要 B 维护者确认，当前已核验的推理权重未绕过哈希检查。
