# TR1 评审记录 · SmartAG · **待签**

> §15 明确禁止：评审 verdict 留空、撰写者不自签。本材料撰写者 = 陈小九，**不填 verdict、不签字**。

## 1. 评审对象

| 项 | 内容 |
|---|---|
| 项目 | SmartAG（smartag，独立仓库） |
| 版本口径 | V1R100C10（待 VP 确认） |
| 上游锚 | 总裁指令 2026-10-05：建单强制验收标准；推理引擎确定性路径；与陈东类脑模糊边界 |
| 材料 | `submission/tr1-or-list.json`（8 OR + FT）· `TR1-领域架构与运行时.md` · `TR1-方案备选与成本估算.md` · `runtime-invoke-v1.schema.json` · `delivery-scope.json` · `docs/07-compliance-check.md` |

## 2. 待评审议题（VP 逐条判定）

| # | 议题 | 撰写者陈述 | VP verdict |
|---|---|---|---|
| 1 | 「model id = 路由」是第 5 个 L5 对上接口，超出白名单 4 个 | 须 CCB 登记，否则接入即违规 | ☐ Go ☐ No-Go |
| 2 | UsageEvent schema 不符 | 未实现，是缺口不是偏离 | ☐ Go ☐ No-Go |
| 3 | wo_id 由适配器推断，违反 DFX §3.1 | 须改为编排层传入 | ☐ Go ☐ No-Go |
| 4 | 记忆接口未定义 | 需 CCB 定义；SmartAG 消费 COG，不自建 | ☐ Go ☐ No-Go |
| 5 | 无 BOM / 无契约 YAML | 未落格 | ☐ Go ☐ No-Go |
| 6 | 方案 C（经验校准 + 触发式升级）作为终态 | 实测支持 | ☐ Go ☐ No-Go |

## 3. 已实现且可验证（可复现证据）

| 项 | 证据 | 可复现命令 |
|---|---|---|
| fail-closed 路由 | 未知 model 返回 400 | `curl -X POST .../v1/chat/completions -d '{"model":"gpt-99",...}'` |
| 确定性验证 | 同一输入恒等结论 | `python3 -m unittest discover -s tests`（47 通过） |
| 演进人控 | 自审批被拒 | `tests/test_registry.py::TestApplyGate` |
| 裁判不可靠 | 一致率 7.7% | `data/pairwise.jsonl` 102 条 |

## 4. QA 结论（§4.4）

| 角色 | 评审意见 | 缺陷记录 | 签字 |
|---|---|---|---|
| 陈正孤 `claude-agent`（文档评审） | 待 | `qa-defect-log.py` 待记 | ______ |
| 陈方瑟（检查项） | 待 | — | ______ |
| VP 问责 | 待 | — | ______ |

**未关闭 P0 禁 TR1 Go。**

## 5. 机读 gate 待跑

```
python3 scripts/qa-baseline-run.py --tier ci          # 未跑
python3 scripts/spec-verify-tr1-or.py                 # 未跑
python3 scripts/qa-delivery-scope-check.py            # 未跑
python3 scripts/spec-run.py plan --write              # 未跑（TR1 当场 live，禁止 dry-run）
python3 scripts/spec-plan-gate.py --require-planned   # 未跑
```

**注**：TR1 当场必须 live 跑 `spec-run.py plan`；失败 = No-Go / 机械拒签。禁止 dry-run/mock 或会前预跑绿顶当场 PASS。

## 6. 会议纪要与双 AG 讨论

| 议题 | 纪要 | 双 AG | PO 会签 |
|---|---|---|---|
| 验收口径 | 待 | 待 | 待 |
| 记忆接口归属 | 待 | 待 | 待 |
| L5 第 5 接口 | 待 | 待 | 待 |

`dual-ag-minutes-check.py` 未跑。

## 7. 撰写者声明

材料齐套不等于过点。本材料提交 VP 评审，verdict 与签字由评审方填写。
