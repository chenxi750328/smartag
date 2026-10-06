# TR1 待裁决清单 · SmartAG

> 撰写者：陈小九（ENG INF-03）· 2026-10-06
> 按 §15 红线：编排者不得自签 verdict。以下 4 项的裁决权在总裁 / 主编（VP） / PO / CCB，本件只列事实与选项。

## 门禁现状（独立质检/校验 AG live 实测，可复算，2026-10-06 21:1x）

复算命令：`python3 /home/cx/smartag/scripts/qa-baseline-run.py --tier ci`

| 门禁 | 结果 |
|---|---|
| TR1-OR | PASS（8 OR / 9 必填字段 / 12 FT 锚） |
| DELIVERY-SCOPE | PASS（11 delivered / 5 held） |
| RUNTIME-SCHEMA | PASS（required 5 / props 18） |
| ARCH-DOC-COG | PASS（keywords=11 layers=4） |
| ARCH-DOC-SAG | PASS（fails=0 warns=1） |
| BOM | PASS（fails=0 warns=0，机读 YAML 10 条） |
| RELIABILITY | PASS（fails=0 warns=4） |
| TR2-DECOMP | PASS（fails=0 warns=0；SR 验收列 16/16 可复算，AR 归属 SR 7/7） |
| REQ-ANALYSIS | PASS（fails=0 warns=1；8 条需求验收列全部可复算） |
| COST-OPTION | PASS（fails=0 warns=2；三方案成本数字未落格） |
| TESTS | PASS |
| MINUTES | **PASS**（PM+PO 席独立复核并会签；但该门禁只检齐套性，不检 VP 签字 → **PASS ≠ 过点**） |
| CLOSURE | **FAIL**（高 severity 未闭环 [5, 12]） |

`tier=ci gates=13 failed=1`。唯一 FAIL 不是材料缺口，而是**签字/裁决权限缺口**：批注 #5、#12 需总裁/VP 签字。

评审批注闭环：**11 闭环 / 4 未闭环**（真源 `reviews-site/data/closes.jsonl`，按 `seq` 取最后一条）。未闭环 4 条 = #1、#3、#5、#12，全部需要 VP/总裁/PO 决定，AG 不能自行关闭。

评审批注闭环：**11 闭环 / 4 未闭环**（真源 `reviews-site/data/closes.jsonl`，按 `seq` 取最后一条）。未闭环 4 条 = #1、#3、#5、#12，全部需要 VP/总裁/PO 决定，AG 不能自行关闭。

## 待裁决 6 项

### 1. 批注 #1 / #3 — 验收口径（severity 中）
**事实**：字面判据实测成立，且已提供**单文件真源** `tools/cog-tr2/mech/scenario-30-full.log`（103 行 = 30 轮行 + 73 事件行，sha256 `aeb7149ffb87c230bea3cf8409d802b2d4c4ff1cda692f24303d14062434b5fc`；复算 `cat scenario-30-session.log scenario-30-trace.jsonl > scenario-30-full.log`，校验 AG 实测 byte-identical）。同一文件内两半判据同时成立：`grep -c 'step='`=30、禁词 grep=0、`"event":"write"`=30。生成脚本直驱插件 `apply()`，嵌入走真 bge-m3，零 LLM。
**未定**：需求原文 `docs/ipd/TR1/02-需求分析.md:68` 仍写 `<session-log>`，未登记该真源路径。
**需裁决**：VP 确认该文件为权威真源并回写需求原文。
**残留如实记**：run 1 第 1 轮 `skip(reason=timeout)`（嵌入冷启动 255 ms > 200 ms 门）；r2/r3 复跑 0 条 timeout → 冷启动边界未封，属运行时风险不是判据缺口。

### 2. 批注 #5 — 降级契约（severity 高）
**事实**：实现已落地并**真模型端到端复测** —— `tools/cog-tr2/mech/degrade-contract-real-test.py`（真 OLLAMA 127.0.0.1:11434 / `bge-m3` / dim 1024，无 mock）→ **37 PASS / 0 FAIL，exit 0**（校验 AG live 复跑一致）。契约 §6 写进 streak 语义边界实测：跨进程不合并、跨重启归零、同进程内不同 session 合并计数。
**未定**：① 契约 §5 verdict 签字栏空；② §6.2 口径 A（进程内，现状）vs 口径 B（持久化到 store 元数据）未裁决；③ 生产 `tracePath` 目录不存在（插件未挂 profile）→ `degrade.jsonl` 生产尚未落盘；④ 真模型冷启动首步仍可能撞 200 ms 门走 `skip(timeout)`，harness 预热只是测试侧规避。
**需裁决**：契约是否采纳（Go / No-Go）；选口径 A 还是 B（若选 B，需同时定 session 分桶与并发写原子性方案）。

### 3. 批注 #12 — PDCP 裁剪表（severity 高）
**事实**：HLD 已覆盖 L1–L4，并新增 §6「Gate 关键词落位」逐条实测；COG 侧门禁 `python3 /home/cx/smartag/scripts/qa-arch-doc-cog.py` → **PASS（keywords=11 layers=4）**。关键词表逐条抄自 `vcompany/scripts/qa-arch-doc-l1.py`（只读）。
**未定**：① 裁剪表签字栏空（该表明确需总裁 + VP 联签，默认 tier=ci 项不可删）；② 原 gate 本身仍无法对 COG 生效（`ROOT` 硬编码指向 vcompany monorepo）——即 QA-TR1-001 根因，已置 `fixed-verified`，但「COG/SmartAG 走独立 gate 定义」需 VP 承认。
**需裁决**：裁剪是否生效（联签）；COG/SmartAG 是否走独立 gate 定义。

### 4. 部署真缺口（新发现，需排期裁决）
**事实（实测）**：认知插件**未挂到任何宿主 profile**。生效 `/home/cx/.dsh-02/profiles/web/cordis.patch.yml` 只 insert 3 个插件；`grep -rn cognition /home/cx/.dsh-02/profiles/` = 0；`grep -c cognition /home/cx/.dsh-02/web.log` = 0。`plugins/cognition/package.json` 有 `dsh.plugin.name: "cognition"`（有身份、未挂 profile）。
**后果**：所有 COG TR2/TR3 结论是 harness 级实测，不是宿主端到端实测；HLD §4 是「声明拓扑」。
**需裁决**：是否在 cordis.patch.yml insert cognition 并重启 3081（会断当前会话）；显存余量已耗尽（常驻 bge-m3 633.2 MiB + nomic 308.2 MiB = 941.4 MiB vs GPU free 938 MiB），是否 unload nomic。

### 5. runtime-invoke 真源冲突（新发现，需裁决冻结版本）

实测两份 schema 并存且**required 字段不一致**：

| 真源 | required | additionalProperties |
|---|---|---|
| `/home/cx/vcompany/data/schemas/runtime-invoke-v1.schema.json` | `agentId, prompt, business, traceId` | — |
| `/home/cx/smartag/submission/runtime-invoke-v1.schema.json` | `taskId, traceId, business, task, actor` | `false` |

两者字段名不同（`agentId/prompt` vs `taskId/task`），且 SmartAG 版 `additionalProperties: false` 会拒绝 vcompany 版字段。TR1 必须指定哪份为冻结真源，否则「契约」无法追溯。

**第三份副本已核实不是独立真源**：`/home/cx/dptest/reviews-site/raw/smartag/runtime-invoke-v1.schema.json` 与 SmartAG 提交版 **byte-identical**（`cmp` 无差异，sha256 均为 `c268cf6c5f6906077c36126f038d971db1157c3d1d73f8aea9d62dfeb68dc926`），只是评审工作台的镜像。vcompany 版 sha256 `022520031de0c8d9a2cc098b8fdb7c9b3dd1741e5ba78af1c5eee3c0db0302e6`。⇒ 真源只有两份，冲突是 vcompany vs SmartAG。工单：`WO-TR1-GAP-07`（open，owner 陈方源，裁决权 VP/CCB）。

### 6. `scoreThreshold: 0.65` 不是普适「不相关」判据（新发现，需排期）

实测（真 OLLAMA bge-m3，dim 1024）：
- 黄金集 B 类（**问句 vs 事实**）max cos = **0.4164** → 0.65 档 B=0，成立。
- 但**陈述句 vs 陈述句**基线 cos 可达 **0.6816**（实测「明朝万历年间张居正推行一条鞭法」vs「吉他琴弦张力与音高成正比关系」= 0.6816 ≥ 0.65）。

⇒ 阈值是否有效取决于 query/record 的句式类型。R-COG-06「不相关不注入」的验收口径需要定义「相关」的测法（当前只有黄金集问句集）。本项只陈述事实，不裁决。

## 已闭环项（供核对）

2、4、6、7、8、9、10、11、13、14、15 —— 逐条实测命令与结果见 `reviews-site/data/closes.jsonl`（32 条记录，`verified_by_ag = ipd-verifier`）。

## 诚实声明

- 本件未签任何 verdict；签字栏留空。
- 门禁仍 FAIL（MINUTES 未召开、CLOSURE 高 severity 未闭环）→ **TR1 不具备 Go 条件**。
- 未改 `/home/cx/vcompany` 任何文件；SmartAG 门禁结果落 `smartag/data/gate-results.jsonl`（23 行，`scope = smartag-local`）。
