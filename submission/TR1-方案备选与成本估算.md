# TR1 · SmartAG 方案备选与成本估算

> 支撑 PDCP。数据来自实测，单价须用当前合同价格填入（未伪造）。

## 实测基线（2026-10-05）

30 真实任务 × 3 后端 = 90 次调用：

| 后端 | 平均延迟 | 总输出 token | 可判定结论通过率 |
|---|---|---|---|
| local（Strata Qwen3.8 Flash-Next Q2_0） | 9.6 s | 14,160 | 33% (3/9) |
| deepseek-flash | 2.68 s | 12,349 | 62% (5/8) |
| deepseek-pro | 7.05 s | 16,414 | 62% (5/8) |

DSH 当日用量：

| provider | 请求 | 输入 token | 输出 token |
|---|---|---|---|
| strata | 111 | 4.40 M | 75.7 K |
| deepseek-official | 1,888 | 4.24 M | 1.60 M |
| ollama | 4,684 | 130.1 M | 3.84 M |
| cursor | 18 | 852 K | 43.6 K |

本地容量 ≈ 360K 输出 token/小时 ≈ 8.6M/天。瓶颈是单序列串行，不是容量。

## 方案 A：全远端

- 成本：全部走 deepseek，按合同单价 × token。**单价未落格** → 无法给出 ¥ 数字；可复算式 `Σ estimatedCostCny`，但 `estimatedCostCny` 字段未实现（QA-TR1-004），故当前成本 = **不可计算**
- 质量：分档不可靠（启发式 63.3%）
- 风险：额度耗尽即停摆（Cursor Ultra 已耗尽，10 月切 DeepSeek）
- 编排者倾向：**不推荐** —— **待 VP 裁决**（无签字，按 §15 不自签）

## 方案 B：静态分档（当前实现）

- 成本：trivial→local，standard→flash，complex→pro。可复算的实测项：本地 Strata decode p50 **81.6 tok/s**（n=1875，`--max-context 262144 --kv int8 --spec 4 --mtp rt`）；小任务本地 9.6 s vs flash 2.68 s（慢 2.8 倍）；本地边际成本 **¥0**（硬件已投入），远端单价未落格
- 质量：分档准确率 63.3%，升级率未知
- 风险：分档错误导致返工，返工成本 > 节省（返工成本未测）
- 编排者倾向：**可作过渡，不可作终态** —— **待 VP 裁决**（无签字）

## 方案 C：经验校准 + 触发式升级

- 成本：便宜后端执行；机械验收失败才升级。可复算项：升级率 = escalation 事件数 / 总决策数，实测 `data/routing-decisions.jsonl` **不存在** → 升级率不可计算；返工率 = fail/(pass+fail)，`verdicts.log.jsonl` 仅 14 条来自 git 历史，SmartAG 自身 verdict = 0
- 质量：可度量（返工率、每条被接受 WO 的成本）
- 前置条件：建单强制验收标准（OR-SAG-004）
- 风险：验收标准提取粗糙（实测 6 条 none-pass 是提取错误）→ 需迭代
- 编排者倾向：**候选推荐** —— **待 VP 裁决**（无签字）。三方案成本数字均未落格，裁决前无法算出可比成本

## 成本归因公式

```
每条被接受 WO 的成本 = Σ(该 WO 所有路由请求成本) / pass 数
返工率 = fail 数 / (pass + fail)
升级率 = escalation 事件数 / 总决策数
```

**当前状态：公式已定义，数据未落。** `verdicts.log.jsonl` 只有 14 条来自 git 历史，SmartAG 自身产生的 verdict 为 0。

## 延迟代价的诚实说明

「尽量用本地算力」不是免费的：小任务上本地比 flash 慢 2.8 倍（9.6 s vs 2.68 s）。RAM 也是约束：35 GiB 总量，实测 Strata RSS **19.26 GiB**（复算 `ps -o rss= -p $(pgrep -f 'engine/strata --serve')`），系统可用 2.1 GiB，swap 已用 10 GiB；若 Ollama 同时加载 27B（~16 GB）会超限。

## 并发约束（实测，2026-10-06，可复算）

复算命令：`python3 /home/cx/dptest/tools/concurrency-overlap-probe.py --backend strata --n 2 --max-tokens 300`
判据事先写死：**重叠因子 = Σ(每请求延迟) / 墙钟**。≈1 表示排队；>1.5 表示真并行。同时记录聚合 decode 天花板（输出 token / 墙钟）。

**Strata qwen3.8-flash-next-q2_0（warm 后，max_tokens=300）**：

| 并发 | 墙钟 | 输出 token | 聚合 tok/s | 重叠因子 | 每会话有效 tok/s |
|---|---|---|---|---|---|
| 1 | 3.08 s | 300 | 97.4 | 1.00 | 97.4 |
| 2 | 6.12 s | 600 | 98.1 | 1.50 | 49.0 |
| 4 | 23.6 s | 2000 | 84.7 | 2.73 | 21.2 |

逐请求时间戳（n=4，max_tokens=500）：四个请求全部 `start=0.0`，`end` 分别 8.3 / 13.8 / 18.6 / 23.6 s。

**结论**：请求确实重叠（不是排队），但**聚合吞吐天花板 ~98 tok/s，单请求已经把它用满**。所以并发不增加容量，只**分摊**容量：N 个会话各得 ~98/N tok/s。N=4 时一个 500-token 回合从 ~6 s 变成 ~24 s。

**必须记录的两次错误结论（留痕）**：
1. 第一次探针用 `max_tokens=8` → 得出「ratio 0.31 → 串行排队」。错：极短请求被 prefill/调度开销主导，吞吐下降是调度噪声。
2. 第二次用 `max_tokens=400` 且只比吞吐倍率 → 得出「1.84× / 2.48× 接近线性」。也不成立：三次重复跑得到 2.28× / 0.94× / 0.41×，因为 c1 基线未真正 warm，数字随热状态漂移。
3. 第三次记录每请求 start/end 时间戳并算重叠因子 → 结论可复核。教训：**测并发必须逐请求落时间戳，只比墙钟或只比吞吐倍率都会得出错误结论。**

**容量风险（实测）**：`qwen3.8:27b-64k` 空闲时正常响应；在 4 并发 + 4 活跃会话负载下返回 HTTP 500，正文 `llama-server startup failed after projector CPU offload retry: ... cudaMalloc failed: out of memory`。`MemTotal 36,945,048 kB / MemFree 343,404 kB / MemAvailable 5,117,244 kB`。⇒ **`/v1/models` 列出 15 个模型，列出 ≠ 可加载**；路由真源必须做健康探测。

**OLLAMA 27B 实测（2026-10-06 20:2x，重叠因子口径，可复算）**：
复算命令 `python3 /home/cx/dptest/tools/concurrency-overlap-probe.py --backend ollama --model qwen3.8:27b-64k --n 2 --max-tokens 100`

| 并发 | 墙钟 | 聚合 tok/s | 重叠因子 | 结果 |
|---|---|---|---|---|
| 1 | 96.13 s | **11.26** | 1.00 | 成功 |
| 2 | 322.14 s | 0 | 2.00 | **两个请求全部超时失败**（探针单请求上限 300 s） |

⇒ **OLLAMA 27B 实例的天花板 ~11 tok/s，且 2 并发直接超时**。它不是「慢一点」，而是**不能承载第二个会话**。另一次单请求实测 481.6 s / 5719 token ≈ 11.9 tok/s，两个口径一致。

（附带缺口：该请求设 `max_tokens=150` 实际生成 5719 token，说明 OLLAMA 侧 `max_tokens` 不生效 —— 归入 `WO-TR2-GAP-02` 的 per-request 账本缺失。）

**N 的定义与推导（数值需 VP 定，AG 不自签）**：
- N 是**每个后端实例**的并发会话上限（一个进程 = 一个预算），不是按「本地/远端」笼统配置，也不是按模型名。
- 上限由**吞吐预算**推导，不是拍脑袋：`N_max = floor(实例聚合 tok/s 天花板 / 每会话最低可用 tok/s)`。
- 按实测天花板代入：Strata ~100 tok/s；若每会话下限取 25 tok/s（待 VP 定）→ `N_max = 4`，但实测 n=4 时每会话只有 19.4 tok/s，已低于该下限，所以**实际安全值是 3**。若下限取 20 → 5；若下限取 49 → 2。
- OLLAMA 27B 天花板 11.26 tok/s，低于任何合理下限 → **该实例 N=1，且需要健康探测**（负载下 OOM）。
- 远端（deepseek-official / cursor）天花板由 API rate limit 决定，与本机资源无关，需分别配置。
- OLLAMA 27B 天花板 ~12 tok/s，低于任何合理下限 → **该实例不应承载并发会话**，只能串行且需健康探测。
- 远端（deepseek-official / cursor）天花板由 API rate limit 决定，与本机资源无关，需分别配置。
- 超限行为必须 fail-closed（退避或改路由到远端），不是静默排队。
- 派发层目前**没有**并发会话计数与上限：复算 `grep -rcE 'active_sessions|concurrent_sessions|session_limit|SESSION_CAP' src/` = **0**。
- 工单：`WO-TR2-GAP-01`，`blocked_by: VP 定并发阈值`。
- 派发层目前**没有**并发会话计数与上限（复算 `grep -rcE 'active_sessions|concurrent_sessions|session_limit|SESSION_CAP' src/` = 0）。
