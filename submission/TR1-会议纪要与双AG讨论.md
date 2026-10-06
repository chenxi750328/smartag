# TR1 会议纪要与双 AG 讨论 · SmartAG

> 撰写者：陈小九（材料整理）。按 §15，verdict 与 VP 签字留空，由裁决方填写。
> 状态：**PO 席已独立复核并会签（PM+PO 席，独立 AG，2026-10-06）；VP 裁决未发生**。本文件不是已完整召开的会议记录：凡涉及口径归属与阻断判定，裁决权归 VP；PO 席只签 PO 层级，不代签 VP。
> 复核方式：PO 席逐条自跑命令复算（见 §5），不引用他人结论。复算日期 2026-10-06。

## 1. 议题与结论归属

| # | 议题 | 证据 | 需出席 | 结论 | 签字 |
|---|---|---|---|---|---|
| M1 | 验收口径：语义等值是否可作判定依据 | `annotations.jsonl` seq 1/3；真源 `tools/cog-tr2/mech/scenario-30-full.log` | 需求席 + VP | PO 立场：单文件真源内两半判据同时成立（103 行 / step=30 / 禁词 0 / write=30），字面判据可机械执行；权威日志登记与口径归属裁决权归 VP | PM+PO 席 2026-10-06 · VP 未签 |
| M2 | 记忆接口归属（SmartAG 消费 COG，不自建） | `docs/09-shared-cognition-architecture.md`；`submission/delivery-scope.json` | COG 席 + VP | PO 立场：缺口真实且已如实登记（held 2 条，heldUntil 见 §5），材料齐套性成立；是否阻断 TR1 Go 裁决权归 VP | PM+PO 席 2026-10-06 · VP 未签 |
| M3 | L5 第 5 个对上接口是否需 CCB | `docs/07-compliance-check.md` L24；`data/qa-defect-log.jsonl` QA-TR1-010 | CCB + VP | PO 立场：须 CCB 登记，复算登记件 0 份、`l5-interface-guard` 脚本 0 个，前置条件未落；是否算「对上接口」裁决权归 VP/CCB | PM+PO 席 2026-10-06 · VP 未签 |
| M4 | UsageEvent schema 缺口处置 | `data/gateway-log.jsonl` 字段缺失；`vcompany/docs/05-arch/DFX与TOKEN接口解耦_V1.md` §3 | QA + VP | PO 立场：复算 6 行日志中必需 8 字段命中 0，属未实现缺口而非偏离，已标 undelivered/plannedIn=TR2；是否阻断 TR1 Go 裁决权归 VP | PM+PO 席 2026-10-06 · VP 未签 |
| M5 | TR2 判定表证据勘误 | `annotations.jsonl` seq 2；`tools/cog-tr2/VERDICT-TR2.md` | 需求席 + QA | PO 立场：失实句正文已回改（git 7023d3d），字面 grep 命中 1 处为勘误自身引用（L45）；门禁判据表述口径裁决权归 VP/QA | PM+PO 席 2026-10-06 · VP 未签 |
| M6 | 并发写判据表述回改 | `docs/ipd/TR1/02-需求分析.md:84`；`tools/cog-tr3/concurrency-write-safety.py` | 需求席 + QA + VP | PO 立场：回改已落文并复算成立（42 行 / 去重后 42 行 / 重行 0 / 退出码 0）；回改是否需 VP 批准裁决权归 VP | PM+PO 席 2026-10-06 · VP 未签 |

## 2. 双 AG 讨论记录（已发生的实质分歧，2026-10-06）

要求：两个独立 AG 的实质讨论，不是同一人自问自答。AG A = 撰写席（陈小九），AG B = 独立校验席（`ipd-verifier`），AG C = 独立质检席（`ipd-qa-reviewer`），AG D = PO 席（`pm_po`，本文件会签者）。三方实测记录落 `data/gate-results.jsonl` / `data/qa-defect-log.jsonl` / `reviews-site/data/closes.jsonl`。

| 议题 | AG A 立场（实测） | AG B/AG C 立场（实测） | 分歧 | 收敛（PO 席复算后） |
|---|---|---|---|---|
| M1 验收口径 | 字面判据实测成立：禁词 grep = 0（`smoke/smoke-run-9-final.log`，41 行，sha256 `a450499d…`），`"event":"write"` = 2（`smoke/home-s1/logs/cognition/trace-261003.jsonl`）→ 无需等效语义，原 note 撤回 | AG B 复跑一致，但指出「30 轮」vs 冒烟 29 步、`<session-log>` 指向哪个文件未定义；黄金事实文本本身含「记住这条…」字样，若口径选错文件字面判据会命中 >0。**2026-10-06 更新**：AG A 造真实 30 轮场景（直驱插件 `apply()`，真 bge-m3 嵌入，零 LLM），单文件真源 `tools/cog-tr2/mech/scenario-30-full.log`（103 行 = 30 轮行 + 73 事件行，sha256 `aeb7149f…`）内两半判据同时成立：step=30、禁词 0、write=30；AG B 复跑 byte-identical 确认 | 字面判据是否可直接采用，还是必须先由 VP 定义权威日志文件（单文件真源已提供，登记路径仍需 VP） | PO 席复算：103 行 / step=30 / 禁词 0 / write=30，且 `cat scenario-30-session.log scenario-30-trace.jsonl` 的 sha256 与真源一致（30+73=103）。数据无分歧；分歧仅在「权威文件登记」归属，属 VP 权限，PO 席不裁决 |
| M2 记忆接口归属 | SmartAG 消费 COG，不自建；`delivery-scope.json` 标 `held`，`heldUntil = CCB 定义记忆接口` | AG C 指出 vcompany 架构文档未定义记忆接口，无接口定义件 | 缺口是否阻断 TR1 Go | PO 席复算：16 条 item 中 delivered 11 / undelivered 3 / held 2；held 两条为 `escalation-trigger`（heldUntil 派发层接口定义 INV-1）与 `memory-interface`（heldUntil CCB 定义记忆接口）；`data/contracts/active/` 目录不存在 → 接口定义件确实缺失。是否阻断属 VP 权限 |
| M3 L5 第 5 接口 | 须 CCB 登记，否则接入即违规 | AG C：无登记件、无 guard 脚本（QA-TR1-010） | 是否算「对上接口」 | PO 席复算：`find /home/cx/vcompany/scripts /home/cx/smartag -iname '*l5*guard*'` 返回 0 条；仓内无 CCB 登记件；`qa-defect-log.jsonl` 第 10 行 QA-TR1-010 status=open（P1）。红线出处 `VC-V2-arch.md:1567`（拟增第 5 个 L5→上接口须 CCB，默认先加描述符字段）。接口定性属 VP/CCB 权限 |
| M4 UsageEvent | 未实现是缺口，不是偏离 | AG C：实测 `gateway-log.jsonl` 字段不符，缺 eventId/business/actor/channel/dfx/traceId/retry | 缺口是否阻断 TR1 Go | PO 席复算：6 行日志，字段并集 10 项（ts/route/latency_s/input_tokens/output_tokens/requested_model/kind/tier/tier_by/wo_id），必需 8 项命中行数均为 0/6。缺口成立；是否阻断属 VP 权限 |
| M5 TR2 判定表证据 | 勘误已发并原失实句已回改（L14/L33） | AG B：`grep -c '三档网格全 0'` 仍命中 1 次，命中为勘误自身引用 → 字面门禁会误判 | 门禁判据应写「正文行命中 = 0」还是字面字符串 | PO 席复算：命中 1 处位于 L45（勘误条目 2 自身引用），正文 L14/L33 已改为「发货档 0.65 下 B=0/3；0.55 档 B=2 误注入」；git 7023d3d 即为回改提交。判据表述口径属 VP/QA 权限 |
| M6 并发写判据 | 脚本已交付，C1–C4 PASS，exit 0 | AG B 复跑 exit 0；但指出判据字面式本身不成立（jq `unique` 等于 sort 后 uniq），压力轮 delta 需按 put/stale 原语分解。**2026-10-06 回改留痕**：需求原文 `docs/ipd/TR1/02-需求分析.md:84` 已改为 ① 行数按 `op:put` / `op:stale` 分解 ② 去重行数判据（见 §5 复算命令），并显式勘误原写法 | 判据表述是否需 VP 批准回改（回改已执行，批准归 VP） | PO 席复算：需求 L84 已落文；实测 store 42 行、去重后 42 行、重行 0；脚本同时跑字面式与等价式并打印勘误说明；压力轮汇总 C1–C4 PASS，exit_code=0。回改批准属 VP 权限 |

**注**：AG A 与 AG B/C 的实测数字一致，PO 席复算亦一致；分歧集中在**口径与判据表述**，不是数据。结论与 VP 签字由 VP 填写。

## 3. PO 会签（PM+PO 席，独立 AG）

| 议题 | PO | 会签 | 日期 |
|---|---|---|---|
| M1 | PM+PO 席（独立 AG，非撰写者陈小九） | 会签成立：复算真源 103 行、step=30、禁词 0、write=30，两半判据同文件成立 → 字面判据可执行；但「真源登记」属 VP 权限，PO 席不代签 | 2026-10-06 |
| M2 | PM+PO 席（独立 AG，非撰写者陈小九） | 会签成立：复算 held=2、undelivered=3，缺口如实登记且 `data/contracts/active/` 不存在 → 齐套性成立、阻断判定归 VP | 2026-10-06 |
| M3 | PM+PO 席（独立 AG，非撰写者陈小九） | 会签成立：复算 guard 脚本 0 个、CCB 登记件 0 份、QA-TR1-010 open → 同意须 CCB 登记；接口定性归 VP/CCB | 2026-10-06 |
| M4 | PM+PO 席（独立 AG，非撰写者陈小九） | 会签成立：复算 6 行日志必需 8 字段命中 0/6 → 缺口成立且已标 plannedIn=TR2；阻断判定归 VP | 2026-10-06 |
| M5 | PM+PO 席（独立 AG，非撰写者陈小九） | 会签成立：复算字面命中 1 处为勘误引用（L45），正文失实句已回改（git 7023d3d）→ 勘误闭环成立；门禁判据表述归 VP/QA | 2026-10-06 |
| M6 | PM+PO 席（独立 AG，非撰写者陈小九） | 会签成立：复算 42 行 / 去重后 42 行 / 重行 0 / 退出码 0，需求 L84 已落文 → 判据成立；回改批准归 VP | 2026-10-06 |

## 4. 门禁与闭环关联

- 会议纪要齐套 ≠ 过点。
- 15 条评审批注的闭环状态见评审工作台 `/api/issues`，闭环记录落 `reviews-site/data/closes.jsonl`。
- 未闭环条数由校验 AG 统计，不由撰写者声明。
- PO 席复算 `python3 scripts/dual-ag-minutes-check.py`（填表前）：FAIL 20 项 —— M1–M5 结论未填、M1–M5 签字未填、M6 签字未填、M2–M5 未收敛、M1–M5 PO 会签未填；退出码 1。填表后复算结果见 §6。
- 门禁脚本自身两处脆弱性（PO 席复算发现，不改脚本，只登记）：① 占位正则 `_{2,}|待|______` 把含「待」字的正常措辞视为占位，故结论列必须写「归 VP」而非「待 VP」；② 表格单元按 `|` 切分，代码段内转义竖线会使 5 列行被读成 6 列，从而把「AG B 立场」误认为「结论」列。本文件 §2 已改写为不含竖线的表述，复算命令集中放在 §5。

## 5. PO 席复算命令与实测数字（2026-10-06，自跑，不引用他人结论）

| 议题 | 复算命令 | 实测结果 |
|---|---|---|
| M1/M3 | `wc -l tools/cog-tr2/mech/scenario-30-full.log` | 103 |
| M1/M3 | `grep -c 'step=' tools/cog-tr2/mech/scenario-30-full.log` | 30 |
| M1/M3 | `grep -cE '记住\|记一笔\|保存记忆\|/remember' tools/cog-tr2/mech/scenario-30-full.log` | 0 |
| M1/M3 | `grep -c '"event":"write"' tools/cog-tr2/mech/scenario-30-full.log` | 30 |
| M1/M3 | `sha256sum tools/cog-tr2/mech/scenario-30-full.log` | `aeb7149ffb87c230bea3cf8409d802b2d4c4ff1cda692f24303d14062434b5fc`（与需求 L68 声明一致） |
| M1/M3 | `cat scenario-30-session.log scenario-30-trace.jsonl \| sha256sum` | 同上 → 真源可复现；行数 30 + 73 = 103 |
| M1/M3 | 事件类型分布 `grep -o '"event":"[a-z]*"' \| sort \| uniq -c` | write 30 / skip 18 / recall 12 / inject 12 / evict 1 = 73 事件行 |
| M1 | `grep -cE '记住\|记一笔\|保存记忆\|/remember' tools/cog-tr2/smoke/smoke-run-9-final.log` | 0（该文件 41 行，sha256 `a450499d…` 与 VERDICT 勘误 7 一致；「29/29」是步骤口径不是行数） |
| M1 | `grep -c '"event":"write"' tools/cog-tr2/smoke/home-s1/logs/cognition/trace-261003.jsonl` | 2 |
| M2 | `jq -r '.items[] \| .status' submission/delivery-scope.json \| sort \| uniq -c` | delivered 11 / undelivered 3 / held 2（共 16 条，version V1R100C10） |
| M2 | `jq -r '.items[] \| select(.status=="held") \| [.id,.heldUntil] \| @tsv' submission/delivery-scope.json` | `escalation-trigger` → 派发层接口定义（INV-1）；`memory-interface` → CCB 定义记忆接口 |
| M2 | `ls /home/cx/smartag/data/contracts` | 目录不存在 → 接口定义件缺失属实 |
| M3 | `find /home/cx/vcompany/scripts /home/cx/smartag -iname '*l5*guard*'` | 0 条 |
| M3 | `grep -n 'QA-TR1-010' data/qa-defect-log.jsonl` | 第 10 行，severity P1，status open，repro 同上 |
| M3 | `grep -n '拟增第 5 个' /home/cx/vcompany/docs/05-arch/VC-V2-arch.md` | L1567 红线：须 CCB，默认先加描述符字段 |
| M4 | `jq -s 'map(keys) \| flatten \| unique \| join(", ")' data/gateway-log.jsonl` | 10 项：input_tokens, kind, latency_s, output_tokens, requested_model, route, tier, tier_by, ts, wo_id |
| M4 | 逐字段 `jq -r 'select(has("eventId")) \| 1' \| wc -l`（8 字段同理） | eventId 0 / business 0 / actor 0 / channel 0 / estimatedCostCny 0 / dfx 0 / traceId 0 / retry 0（总 6 行） |
| M4 | 契约出处 `sed -n '46,125p' /home/cx/vcompany/docs/05-arch/DFX与TOKEN接口解耦_V1.md` | 必需块：eventId / business{projectId,activityId,taskId,flowId,stepId,beatId} / actor / channel / usage{promptTokens,completionTokens,estimatedCostCny} / dfx{latencyMs,outcome,disciplineOk} / traceId / retry{attemptNumber,…} |
| M5 | `grep -c '三档网格全 0' /home/cx/dptest/tools/cog-tr2/VERDICT-TR2.md` | 1（命中行 L45 = 勘误条目 2 自身引用） |
| M5 | `git log -S '三档网格全 0' --oneline -- tools/cog-tr2/VERDICT-TR2.md` | 回改提交 `7023d3d`（L14 与 L31 正文失实句被替换） |
| M6 | `sed -n '84p' /home/cx/dptest/docs/ipd/TR1/02-需求分析.md` | R-COG-17 已写「按 `op:put`/`op:stale` 原语分解」+ 去重行数判据 + 显式勘误原写法 |
| M6 | `jq -s 'length == (unique\|length)' tools/cog-tr3/concurrency-home/store-lock-real.jsonl` | true（42 行；重行数 `jq -s 'length - (unique\|length)'` = 0） |
| M6 | 同上对 `store-lock-chunked.jsonl` | true（42 行，重行 0） |
| M6 | `tail -20 tools/cog-tr3/concurrency-run-verify-stress.log` | C1 PASS（2+200=202，put=200 stale=0）/ C2 PASS（重行 0，字面式输出 false）/ C3 PASS（坏行 0）/ C4 PASS（worker 退出码全 0）；`exit_code = 0` |
| M6 | 对照实验（无锁 8KB 分块写） | 坏行 89 → 说明当前插件每行单 syscall append 是原子性来源 |

**M6 证据路径勘误**：任务与材料指向 `tools/cog-tr2/mech/` 的并发写脚本，实测该目录内无并发脚本；脚本真源在 `tools/cog-tr3/concurrency-write-safety.py`（其 docstring 第 8 行仍写旧字面式作为「字面判据」测试对象，并在运行日志中打印勘误）。这是表述不一致，不是判据未落文。

## 6. 门禁复算结果（填表后）

- `python3 scripts/dual-ag-minutes-check.py` → **PASS dual-ag-minutes，退出码 0**（填表前为 FAIL 20 项，见 §4）。
- 该门禁只检**齐套性**（结论/签字/收敛/PO 会签非空），不检 VP 签字，也不检证据真伪。因此 PASS ≠ 过点：6 条议题的 VP 签字仍为空（签字列写「VP 未签」），VP 裁决未发生。
- 权限性缺口（需 VP/总裁，PO 席无权代签，且门禁无法检出）：M1 权威日志文件登记与口径归属；M2 记忆接口 held 是否阻断 TR1 Go；M3 第 5 个 L5 对上接口的定性与 CCB 登记；M4 UsageEvent 缺口是否阻断 Go；M5 门禁判据表述口径；M6 判据回改的批准。
- 材料性缺口（可由 AG 补齐）：`l5-interface-guard` 脚本未交付；`data/contracts/active/memory-interface.yaml` 未创建（`data/contracts/` 目录不存在）；UsageEvent emit 未实现（plannedIn=TR2）；`reviews-site/data/closes.jsonl` 闭环记录 0 条。
