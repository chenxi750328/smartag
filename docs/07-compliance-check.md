# SmartAG 与 vcompany 架构契约符合性检查

真源：`vcompany/docs/05-arch/VC-V2-arch.md`（自称唯一权威）· `docs/05-arch/L1-L5运行时分层词典_V1.md` · `docs/05-arch/DFX与TOKEN接口解耦_V1.md` · `docs/05-arch/M0-调度方案组件设计_V1.md`

> 注意 DEBT-03：词典引 `docs/03-ipd/VC-V1-架构设计.md` 为权威，VC-V2-arch.md 自称唯一权威。本检查以 V2 为准，冲突处标注。

## 1. 分层落格

| SmartAG 组件 | 应属层 | 面 | 现状 |
|---|---|---|---|
| 路由网关 `src/gateway` | L5 runtime-adapter / route-selector | 数据(+控制路由) | 落格正确 |
| 分档器 | L5 route-selector | 控制 | 落格正确 |
| 确定性验证引擎 | L5 checker（纯函数） | 控制 | 落格正确，纯函数 ✅ |
| Artifact registry | L4 evolution-ledger / L5 | 管理 | 落格正确 |
| 度量面板 | L2 dashboard | 管理 | 落格正确 |
| 认知层 | **未定义** | — | vcompany 四篇文档未定义记忆接口 |

**红线**：不得自建第二套 L1；不得用目录名代替层号；契约 YAML `archLayer` 只允许 L2|L3|L4|L5。SmartAG 目前没有契约 YAML → **未落格**。

## 2. 接口契约逐条核对

| 要求 | 出处 | SmartAG 现状 | 结论 |
|---|---|---|---|
| L5 对上白名单仅 `invoke/capabilities/outbox/health`，不得旁路 | §5.3 / §5.7.2 | 网关暴露 `/v1/chat/completions`、`/v1/models`、`/health`；「model id = 路由」是 L5 接口扩展 | **需 CCB 登记**（`l5-interface-guard` 机判） |
| 必须 emit UsageEvent（pending + final） | DFX §3 | 网关日志字段：ts/wo_id/route/tier/latency_s/input_tokens/output_tokens | **不符合**：缺 eventId、business{projectId,activityId,taskId,flowId,stepId,beatId}、actor、channel、usage{promptTokens,completionTokens,estimatedCostCny}、dfx{latencyMs,outcome,disciplineOk}、traceId、retry{...} |
| traceId + business 由编排层生成，适配器原样附带，AG 后端不得自造 businessId | DFX §3.1 | 网关自造 wo_id 从文本正则提取 | **不符合**：wo_id 应来自派发层，不应由适配器推断 |
| checker `verify` 为纯函数、无 IO | A4 / §6.2 | `verifier.verify()` 纯函数 | **符合** ✅ |
| outbox 字段 route/start/finish/content/receipt，缺字段 FAIL，taskId 幂等 | §5.3 / §5.6 | 未实现 | **未实现** |
| 真源 = 版本化机读 `data/*.json`，状态不可手改 | §5.4 / INV-3 | registry.json 在 git 内，但无验真 | **部分符合** |
| 能力/任务类型注册走数据真源 | §2.1 | `data/ag-capability-registry.json` 存在，但未接入 vcompany tasktype-registry | **未接入** |
| 可观测性：health 不可用须降级不静默 | §5.3 | `/health` 返回后端存活布尔值 | **符合** ✅ |
| 无 BOM 条目 = 未完成架构 | §5.2 注 / §13.2.4 | SmartAG 无 BOM 条目 | **缺口** |

## 3. 五条不变量（INV）核对

| INV | 要求 | SmartAG 现状 | 处理 |
|---|---|---|---|
| **INV-1** 单一派发，只有 PO 能 spawn，AG 间无横向调用 | 升级/重跑必须走 dispatch | 未实现升级，无横向调用 | 设计约束已记录；实现时必须走 dispatch |
| **INV-2** 贵资源事件门控，空闲 0 token | 无事件不得唤醒 | 分档歧义时调本地 LLM；有 400 字符缓存 | **部分符合**：缓存减少唤醒，但仍是「请求即唤醒」，非事件门控 |
| **INV-3** 真源版本化机读，绿点必须可信，不可手改 | 状态不可手改 | registry 在 git，无验真脚本 | **缺口**：需 checker 验真 |
| **INV-4** 演进须人控，AI 提案不自升级，apply 须 VP/CEO | 禁直写 active，默认 shadow | 已改为 shadow → apply(approver) → active，且 approver ≠ source | **已修复** ✅（47 测试覆盖） |
| **INV-5** fail-closed：未知路由/伪造证据/未认证一律拒 | 默认 deny | 网关未知 model 原本回退到 local-flash-next | **已修复** ✅：`resolve_route` 返回 None → 400 |

## 4. 已修复的违规

1. **INV-5 fail-open**：`if route not in BACKENDS: route = "local-flash-next"` → 改为拒绝并返回允许列表。测试：`resolve_route("gpt-99") is None`。
2. **INV-4 自升级**：artifact 状态从 `verified`（可直接执行）改为 `shadow` → `apply(approver)` → `active`；`approvedBy == source` 拒绝；shadow 不可执行。测试 6 条。

## 5. 未解决缺口（按严重度）

| # | 缺口 | 影响 |
|---|---|---|
| 1 | UsageEvent schema 不符 | 成本与 DFX 无法向上上报，度量面板是孤岛 |
| 2 | wo_id 由适配器正则推断，而非编排层传入 | 违反 DFX §3.1，成本归因不可信 |
| 3 | 无 outbox 实现 | 无法产出可验真证据，TR1 必过项缺失 |
| 4 | 无契约 YAML `data/contracts/active/*.yaml` | 层/面归属未声明，落格不成立 |
| 5 | 无 BOM 条目 | 「无 BOM 条目 = 未完成架构」 |
| 6 | 只加 OR 不补 FT | §14.0 明确禁止；SmartAG 8 条 OR 无行为锚 |
| 7 | 评审 verdict 留空、撰写者自签 | §15 明确禁止；本 TR1/TR2 材料正是如此 |

## 6. 与认知层（COG）项目的合并

COG 已到 TR2：OR-COG-001..007 → F-COG-01..07。

| COG FEATURE | 内容 | SmartAG 关系 |
|---|---|---|
| F-COG-01 自动认知沉淀 | 非日记式、实时共享记忆 | SmartAG 应**消费**，不重复实现 |
| F-COG-02 语义唤起注入 | 语义相关性唤起 | SmartAG 的分档可受益于唤起，但不实现检索 |
| F-COG-03 遗忘淘汰与预算 | 预算封顶 | SmartAG 的上下文预算属于此 |
| F-COG-04 loop 内生效与降级 | 生效于 agent loop | SmartAG 推理引擎也在 loop 内，边界需明确 |
| F-COG-05 单会话长程受益 | — | 无冲突 |
| F-COG-06 配置与职责分工 | 上下文管理分工 | **这是合并接口所在** |
| F-COG-07 共享数据并发写安全 | 迁移保护 | SmartAG 的账本写入需遵守 |

**合并方式**：
1. 撤销 OR-SAG-002「智能记忆」，改为「SmartAG 消费 COG 记忆接口」
2. SmartAG 贡献两个记忆域：决策记忆（routing-decisions）与结果记忆（verdicts），作为 COG 的领域数据源
3. 接口形态：SmartAG emit UsageEvent 形状记录，COG ingest；检索架构由 COG 决定
4. 边界：COG 负责记忆存取与预算；SmartAG 负责路由决策与确定性验证

## 7. 流程缺口（本材料自身的问题）

TR1 准入清单（`docs/03-ipd/TR1-Checklist`）要求，SmartAG 目前**全部未满足**：

- `data/tr1-or-list.json` 九项字段 OR — 未提交
- TR1-需求分析 / 领域架构与运行时 / 方案备选与成本估算 / 编排竞争分析 — 未提交
- `data/schemas/runtime-invoke-v1.schema.json` — 未提交
- Workflow 反模式清单 §3 全勾 — 未做
- 评审记录（华为模版，含 §4.4 QA 结论） — 未填
- 按议题会议纪要 + `meeting-minutes-registry.jsonl` — 无
- 双 AG 讨论（验收口径/spawn/benchmark）+ PO 会签 — 无
- QA 文档评审（陈正孤 `claude-agent`）+ `qa-defect-log.py` 缺陷记录 — 无
- `qa-baseline-run.py --tier ci` PASS — 未跑
- delivery-scope 登记 — 未填

**结论：SmartAG 目前是「自己推进」，不是 IPD 推进。** 材料存在不等于过点。
