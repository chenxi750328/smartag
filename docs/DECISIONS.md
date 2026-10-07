# 决策记录（SmartAG / COG）

> 规则：AG 不得自签裁决（§15）。本文件中的 verdict 必须标注**裁决人**与**渠道**。
> 渠道若不是 CCB 签字闸，须明确说明，以便审计时判断强度。

---

## DEC-20261007-01 · Strata `--kv q4_0` 是否采纳为生产配置

- **verdict：No-Go（暂不采纳）**
- **裁决人**：总裁
- **渠道**：本会话直接指令（2026-10-07 09:3x），**未走 CCB 签字闸**
- **关联**：`WO-TR2-GAP-04`（OR-SAG-006 / F-SAG-09 / GAP-KV-01）
- **裁决理由（总裁原话）**：「q4_0 是否采纳 影响质量情况不明，暂时不采纳。」

### 依据（可复算）

**性能收益（本机实测，同口径 A/B）**
真源 `/mnt/h/runbook/strata-ab/fixed-{baseline-int8,variant-kv-q4}.json`

```
decode p50  98.9 → 113.8   (+15.1%)
decode p95 104.4 → 117.0
聚合 tok/s  89.22 → 100.73  (+12.9%)
10 条总墙钟 34.53 → 31.29 s
逐条 decode 10/10 更快
```

**收益归因（不是显存）**
```
VmRSS      29,702 → 28,039 MiB   (−1,663)
RssShmem   27,413 → 25,733 MiB   (−1,680, −6.1%)  ← 主机页锁
RssAnon    不变
VRAM       24,489 → 24,464 MiB   (−25 MiB ≈ 0)
```
⇒ 「q4_0 省显存」在本配置下不成立：`--kv-resident` 把 KV 放在 pinned RAM，显存由 expert slots 主导。

**质量代价（上游 bench，非本机复算）**
`/home/cx/src/Strata/bench/results/2026-10-27-kv-q4/README.md`（实际目录 `2026-09-27-kv-q4`）
- int8 与 fp16 不可区分
- q4_0 KL 为 int8 的 **2.6–4.2×**
- 文档困惑度 +8% @1K，+12% @8K
- 代码/对话近中性
- needles 5/5（含 262K）

**为什么「不明」是准确判断**
1. 上游质量数据只测到 **8K** 上下文；我们的会话是 **211,782 / 262,144** —— 风险区间未覆盖。
2. 262K 档的 KL / 困惑度**未测**。
3. 本机无法复算 KL：引擎 `/v1/chat/completions` 不返回 `logprobs`（实测带 `"logprobs": true` 时 `choices[0]` 无该键），官方 teacher-forced 工具 `tools/kv_precision_compare.py` 本机缺失。
4. 每相位只有一次实例启动（n=10 是请求数，不是重复试验）⇒ **无 run-to-run 方差**。
5. 本轮未挂 `--watch` 看护，无翻转记录。

### 重新开启条件（什么会让这个决策改变）

跑 `tools/strata-kv-quality.py` 的正式对照，产出四项可复算输出：

```
n_samples / prompt_set{ids, sha256} / top1_agreement / kl_mean(null + 原因)
```

判据：
- 在 **128K 与 256K** 两档 needle 命中率不下降（当前 8k/depth50 = 1.0）
- 贪心一致性（temperature=0，`enable_thinking:false`）top1 一致率 ≥ 阈值，且 `n_excluded` 可解释
- 至少 2 次重复实例启动，给出方差
- 挂 `--watch` 记录看护翻转

满足后重新提交 CCB，由总裁/VP 在签字闸签署。

### 审计说明

本条 verdict 来自会话指令，不是 CCB 签字闸产物。按我们已落格的规则：**签字闸能防手滑自签，不能防蓄意伪造**（`bridge.mjs` L280 无条件传 `--source feishu-owner`）。因此本记录的可信度依赖「总裁直接指令」这一事实，而非机械验证。若需要机械可验证的签字，应在飞书群内发 `#ccb 签字 <编号> 通过|驳回`。
