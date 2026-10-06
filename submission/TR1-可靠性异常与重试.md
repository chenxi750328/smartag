# TR1 可靠性、异常与重试 · SmartAG

> 撰写者：陈小九。对齐 `vcompany/docs/03-ipd/TB-001-可靠性异常与重试_V1.md`（只读引用，不修改 vcompany）。
> 用途：TR1 准入第五件。非正常路径必须可执行、可观测、可预算。

## 1. 异常分类与默认策略

| 代码 | 类型 | SmartAG 实例 | 默认策略 | 可观测证据 |
|---|---|---|---|---|
| **E1** 瞬时 | 网关 5xx / 超时 | Strata 256K 解码超时 | 退避重试 ≤2，每次记 attempt | `data/gateway-log.jsonl` `attempt` 字段 |
| **E2** 模型 | 空输出 / 格式不符 | LLM 裁判返回非 JSON | 缩短 prompt 重试 1 次；仍失败 → 降级 heuristic | `routing-decisions.jsonl` `by=heuristic-fallback` |
| **E3** 纪律 | 越权调用贵模型 | 小任务走 PRO | **不重试**，标记 + 纪律分 0 | `routing-decisions.jsonl` tier 与任务 tier 不符 |
| **E4** 环境 | 本地引擎不可用 | Strata RSS 31GiB / 35GiB 溢出 | 不重试 spawn；切 OLLAMA 或人工 | `PERF-strata-256k.md` |
| **E5** cap | 单人/团队预算破 | 单 WO 成本 > cap | 停止该 AG；VP 批扩容 | UsageEvent `estimatedCostCny` |

## 2. 状态机

```text
pending → running → green
        ↘ failed → retry_wait → running → …
        ↘ failed_final（超过 maxAttempts）
        ↘ skipped（VP 批准免测）
```

| 字段 | 说明 | 当前实现 |
|---|---|---|
| `status` | 六态 | 部分（缺 `retry_wait`） |
| `attempt` | 第几次尝试 | 未实现 → 缺陷 |
| `maxAttempts` | 上限 | 未实现 → 缺陷 |
| `dfx` | 异常代码 E1–E5 | 未实现 → 缺陷 |

**缺口如实记录**：UsageEvent 未实现 `attempt` / `dfx` / `estimatedCostCny` 字段。这是缺口，不是偏离。缺陷编号见 `data/qa-defect-log.jsonl`（质检 AG 产出）。

## 3. 防 TOKEN 浪费的硬规则

1. 重试 = 续跑，不是整任务重跑。已产出 80% 不得从零开始。
2. 贵资源（PRO/27B）必须事件门控（INV-2），不得无条件调用。
3. 降级必须显式：`no_hit` / `timeout` / `budget` 三种降级契约走 P7 trace，不得静默。
4. 未知 model → 400 fail-closed（INV-5），不得默认兜底。

## 3b. 运行时资源互斥：有实现，但**没有强制**（实测，2026-10-07，可复算）

总裁裁决「Strata 与 27B 互斥」是运行时安全约束。实测现状：

**机制存在，但是人工开关**：

```bash
ls -la /usr/local/bin/llm-switch
# lrwxrwxrwx ... /usr/local/bin/llm-switch -> /home/cx/switch_model.sh
```

脚本头原文：「llm-switch —— 本机大模型一键互斥切换；Strata Flash-Next 256K (8080) <-> Ollama Qwen3.8 27B (16K~256K)；24GB 显存放不下两个，只能二选一」。

复算确认脚本**自身顺序自洽**（`/home/cx/switch_model.sh` L117–130）：

```
strata)  stop_strata → unload_27b → wait_vram $VRAM_NEED_MIB → start_strata
27b)     stop_strata → wait_vram 18000 → load_27b (keep_alive:-1)
off)     stop_strata → unload_27b
```

**三个真实缺口**：

1. **绕过脚本的启动方不受约束**。实测当前状态就是并存：
   ```
   curl -s http://127.0.0.1:11434/api/ps
     → qwen3.8:27b-128k, expires_at 2319-01-16 (Forever), size_vram 13,907,913,603 B = 13,262 MiB, ctx 131072
   Strata: GPU 23,993 / 24,564 MiB, free 146 MiB
   ```
   没炸是因为 27B 是 30%/70% CPU/GPU 卸载 —— 侥幸，不是设计。成因：外部启动方（`sudo systemctl start strata`）不经过 `llm-switch`。复算 `grep -rcE 'mutex|exclusive|互斥' serve/` = **0**。

2. **脚本自己的显存门槛是 fail-open**（L120）：
   ```
   wait_vram "$VRAM_NEED_MIB" || say "  ! 显存不足，仍尝试启动"
   ```
   显存不足时只警告仍启动 ⇒ 违反 INV-5。复算：`grep -n '仍尝试启动' /home/cx/switch_model.sh` 命中 1。

3. **`load_27b` 用 `keep_alive:-1` 永久钉住模型**（L79），使模型状态脱离工具控制；而 `unload_27b` 用 `keep_alive:0`（L54）。全文只有这两处 `keep_alive`（`grep -n` 证实）。

**结论（治理含义）**：运行时安全约束不能依赖调用方自觉，必须在 **systemd 层强制**。工单 `WO-TR2-GAP-06`：把 llm-switch 从「人工脚本」升级为「自动裁决/强制」（或在运维清单中明确宣告为人工流程并加机械前置检查）。

可机械复算的验收标准：

| # | 判据 | 复算命令 |
|---|---|---|
| ① | 二选一状态下另一后端路由返回 409 或改路由 | 构造 27B 常驻 → 请求 Strata 路由，期望非 200 |
| ② | 账本落 `backend_mutex` 事件 | `grep -c backend_mutex reviews-site/data/routing-decisions.jsonl` ≥ 1 |
| ③ | `llm-switch status` 判据与运行时一致（含 GPU 总量对账） | 对比 `llm-switch status` 与 `nvidia-smi` 总量 |
| ④ | `llm-switch 27b` 后 `expires_at` 不是远期值 | `curl -s http://127.0.0.1:11434/api/ps \| jq -e '.models[].expires_at < (now+86400)'` |
| ⑤ | `llm-switch strata` 显存不足时**拒绝启动并退出非零** | 构造显存不足 → 退出码 ≠ 0 且 `systemctl is-active strata` 仍 inactive |
| ⑥ | `strata.service` 有 `ExecStartPre` 守卫：27B 常驻时拒绝启动 | 27B 常驻下 `sudo systemctl start strata` 必须失败并留日志 |

**边界必须写清楚**：⑥ 的守卫若 ollama 未运行，`/api/ps` 返回空 ⇒ 应视为「无冲突」放行，不能误判为拒绝。否则守卫本身成为新的 fail-open/fail-closed 混淆源。

**四情形失败分类（歧义一律拒绝）**：

| 情形 | 判定 |
|---|---|
| HTTP 200 + `models` 为空 | ALLOW（无冲突） |
| HTTP 200 + `models` 有模型 | REFUSE |
| 不可达（连接失败/超时） | ALLOW（ollama 未运行 ⇒ 不可能常驻） |
| 可达但 4xx/5xx、非 JSON、缺 `models` 键 | REFUSE（无法确认安全性） |
| 守卫自身异常 | 未知状态 ⇒ 绝不放行（退出码 3，与门禁 rc=3 语义一致） |

**⚠ 规格 ≠ 实现（复算留痕）**：`tools/strata-phase.sh` L27–33 的预检实测仍是 fail-open —— `except Exception: print('[]')` 把「可达但非 JSON」与「缺 `models` 键」都归为放行。复算证据：

```bash
curl -s -m 5 http://127.0.0.1:11434/api/nonexistent | <同段 python>   # → []（实际放行）
curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:11434/api/nonexistent  # → 404
grep -rcE 'unreachable|http_status|ALLOW|REFUSE' tools/*.sh          # → 0（分类表不在代码里）
```

⇒ 教训：**判据写在文档里不等于判据生效**。门禁、守卫、验收标准都必须有可复算的实现，否则「已收紧」只是叙述。这条与 §15 的「gate 转绿必须靠材料，不是靠判据放水」是同一类风险。

**待授权（不自签）**：`sudo -n systemctl enable strata`（复算判据：`systemctl is-enabled strata` → `enabled` 且 `ls /etc/systemd/system/multi-user.target.wants/ | grep strata` 命中）；ollama `keep_alive` 改为有限值。

## 4. 可复现验证命令

```bash
# fail-closed
curl -s -X POST http://127.0.0.1:8100/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"gpt-99","messages":[{"role":"user","content":"hi"}]}'
# 期望：HTTP 400

# 降级契约可见性
grep -c 'heuristic-fallback' /home/cx/dptest/reviews-site/data/routing-decisions.jsonl
```

## 5. 评审 verdict（留空）

| 项 | verdict | 签字 |
|---|---|---|
| 异常分类覆盖 E1–E5 | ☐ Go ☐ No-Go | ______ |
| 重试不浪费 TOKEN | ☐ Go ☐ No-Go | ______ |
| 缺口如实记录 | ☐ Go ☐ No-Go | ______ |
