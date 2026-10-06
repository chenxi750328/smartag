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

**资源互斥规则（总裁裁决 2026-10-06，可复算）**：
本机 Strata 与 27B llama-server **互斥** —— 不是内存约束，而是**显存约束**。复算命令：

```
/usr/lib/wsl/lib/nvidia-smi --query-gpu=memory.total,memory.used,memory.free --format=csv
curl -s http://127.0.0.1:11434/api/ps
```

实测：GPU 24,564 MiB；Strata 常驻占用 19,778 MiB（free 4,361 MiB）；`qwen3.8:27b-64k` 加载需 15,224 MiB VRAM（`/api/ps` 的 `size_vram`）。19,778 + 15,224 = 35,002 MiB > 24,564 MiB ⇒ **不能同时加载**。这就是先前 `cudaMalloc failed: out of memory` 的真实原因。

推论：派发层不能把「本地」当作一个池，必须把 Strata 与 27B 当作**两个互斥的本地实例**，选一个常驻，另一个只在显存释放后才可用。复算端点：`http://127.0.0.1:8300/api/resources`。

**N 的定义与推导**：
- N 是**每个后端实例**的并发会话上限（一个进程 = 一个预算），不是按「本地/远端」笼统配置，也不是按模型名。
- 上限由**吞吐预算**推导：`N_max = floor(实例聚合 tok/s 天花板 / 每会话最低可用 tok/s)`。
- **Strata**：天花板 ~101 tok/s。若每会话下限取 25 tok/s → 名义 `N_max = 4`；但实测 n=4 时每会话仅 19.4 tok/s，已低于该下限，所以**实际安全值 3**。每会话下限的数值仍需 VP 定。
- **OLLAMA 27B**：天花板 11.26 tok/s，2 并发直接超时 → **默认 N = 1**（总裁 2026-10-06 裁决：27B 暂时按并发 1 设计）。探针范围限定到 Strata，27B 不再跑并发探针。
- **远端**（deepseek-official / cursor）天花板由 API rate limit 决定，与本机资源无关，需分别配置。
- 超限行为必须 fail-closed（退避或改路由到远端），不是静默排队。
- 派发层目前**没有**并发会话计数与上限：复算 `grep -rcE 'active_sessions|concurrent_sessions|session_limit|SESSION_CAP' src/` = **0**。
- 工单：`WO-TR2-GAP-01`，`blocked_by: VP 定并发阈值`（Strata 的每会话下限数值）。

## 本地实例参数 A/B（实测，2026-10-07 01:35–01:40，可复算）

总裁 GO 后由独立 AG 执行，我独立复算 artifacts 确认数字一致。真源：`/mnt/h/runbook/strata-ab/fixed-baseline-int8.json` 与 `fixed-variant-kv-q4.json`。

**方法**：介入式，停生产实例 → 起变体 → 身份校验（`/metrics.engine.kv` 与配置期望值比对）→ 同 prompt、同顺序、同 `max_tokens=400`、n=10 请求。两个相位都是冷启动。停机三重校验：unit 非 active ∧ `:8080` 空闲 ∧ engine 进程消失。

| 指标 | 基线 `--kv int8` | 变体 `--kv q4_0` | 变化 |
|---|---|---|---|
| decode p50 | 98.9 | **113.8** | **+15.1%** |
| decode p95 | 104.4 | 117.0 | +12.1% |
| prefill p50 | 28.2 | 31.8 | +12.8% |
| 聚合 tok/s（按实例，总输出÷墙钟） | 89.22 | **100.73** | **+12.9%** |
| 10 条总墙钟 | 34.53 s | 31.29 s | −9.4% |
| 首请求墙钟 | 5.43 s | 4.84 s | −10.9% |
| GPU used | 24,489 MiB | 24,464 MiB | −25 MiB（≈0） |
| vram free | 0 | 0 | 无变化 |

逐条 decode（10/10 条都更快，不是单点侥幸）：

```
int8  [108.7, 104.4, 100.6, 98.4, 98.2, 97.0, 99.4, 100.1, 97.7, 75.3]
q4_0  [114.0, 113.7, 122.4, 117.0, 114.4, 106.5, 115.4, 113.6, 106.2, 82.0]
```

**最有价值的量：收益发生在主机页锁，不是显存**

| | VmRSS | RssShmem（页锁） | RssAnon | VmSwap | 页锁占比 |
|---|---|---|---|---|---|
| 基线 int8 | 29,702 MiB | **27,413 MiB** | 2,128 MiB | 0 | 92.3% |
| 变体 q4_0 | 28,039 MiB | **25,733 MiB** | 2,147 MiB | 0 | 91.8% |
| 差 | −1,663 MiB | **−1,680 MiB (−6.1%)** | +19 MiB | — | — |

⇒ 结论：`--kv q4_0` 在本配置下**省的是主机页锁内存（1.68 GiB）并提速**，**不省显存**（VRAM 由 expert slots 主导，`--kv-resident` 把 KV 放在 pinned RAM）。「q4_0 省显存」这个常见假设被实测否证。

**必须标注的局限（不粉饰）**

1. **每相位只有一次实例启动**（n=10 是请求数，不是重复试验）⇒ 无 run-to-run 方差。10/10 条一致变快、差值 13–15% 大于噪声，判为真实效应，但**不是重复实验**。
2. **本轮未测质量**：只测速度与内存。质量数据来自上游 bench（我独立读取核实，见下）。
3. **本轮未挂 `--watch` 看护**，无「翻转次数」记录；`gate-ledger.jsonl` 记录 r1 rc=1（299.6 s 卡线）→ r2 rc=0 + 兜底一致 OPEN，GATE_ERROR=0，两判据无不一致。
4. 生产停机 01:35:32–01:40:20，约 4 分 48 秒。
5. **`--expert-cache` 递增的 OOM 风险仍是推断，未实测**。

### 质量代价（上游 bench，我独立读取核实）

真源 `/home/cx/src/Strata/bench/results/2026-09-27-kv-q4/README.md`（teacher-forced，`tools/kv_precision_compare.py`，同文本、同固定专家集 Q2_0 3,000 slots、`--adapt-swaps 0`，只有 `--kv` 不同，fp16 为参考）：

| 文本 | KV | 与 fp16 同 top-1 | 平均 KL | 困惑度 | vs fp16 (nats/token) |
|---|---|---:|---:|---:|---:|
| code agent (512) | int8 | 98.4% | 0.014 | 2.649 | −0.011 ± 0.006 |
| | q4_0 | 95.7% | 0.030 | 2.598 | −0.031 ± 0.014 |
| document (1,024) | int8 | 95.6% | 0.009 | 30.18 | +0.012 ± 0.005 |
| | q4_0 | 91.3% | 0.039 | 32.26 | **+0.078 ± 0.011** |
| chat (1,024) | int8 | 95.5% | 0.009 | 18.24 | −0.003 ± 0.005 |
| | q4_0 | 90.7% | 0.028 | 18.52 | +0.012 ± 0.008 |
| document, 8K（每 8 个位置） | int8 | 92.3% | 0.114 | 7.63 | −0.013 ± 0.020 |
| | q4_0 | 88.0% | 0.297 | 8.65 | **+0.112 ± 0.037** |

关键事实：
- **int8 与 fp16 不可区分**（各处都在 2 个标准误差内）。
- **q4_0 有可测的精度代价，且随上下文增长而增大**：document 困惑度 +8% @1K、+12% @8K；与 fp16 的 KL 是 int8 的 **2.6–4.2 倍**；code 与 chat 接近中性。
- **检索不受影响**：`--kv q4_0 --kv-resident 32768` 下 needles **5/5**（1K、32K、128K 的 10% 与 90% 深度、262K）。
- **上游自己的决定**：int8 保持默认，q4_0 作为用户选项（`--kv q4_0` 或 setup 在 >8K 上下文时询问）。

**这条对本组织特别关键**：我们的会话上下文实测已达 **211,782 / 262,144**（会话 `fa35b804`）。精度代价随上下文上升，而 8K 以上的长上下文 KL 数据只有 8K 档，**262K 档的 KL/困惑度未测**（needles 通过不等于困惑度通过）。所以「+13% 吞吐」与「长上下文精度风险」是同一个决策的两面，不能只报前者。

**先前无效实验的留痕（必须记录，否则后人误读）**：2026-10-06 22:52 / 23:25 的 `ecache12800`、`ecache13200` 均为 rc=5（未等到窗口）；2026-10-07 01:10 的 `kv-q4` 因 `systemctl stop strata` 不带 sudo（该单元是**系统级**，`systemctl --user` 里没有它）导致变体从未启动，所谓变体指标实为生产实例（`kv=int8`）。复算证据：`kv-q4.server.log` 只有 `port 8080 is already in use`；`kv-q4.engine.log` 不存在；`ps -p 5648` 显示 systemd 进程自 18:37 未变。**结论：01:35 这次是这台机器上第一次真正跑成的 Strata 变体实验。**

**对 TR1 的影响**：`N_max` 的实测天花板从 ~101 tok/s 更新为 **100.7 tok/s（q4_0）** / **89.2 tok/s（int8）**，同量级，结论不变；若采纳 q4_0，每会话有效 tok/s 预算可提升约 13%。采纳与否需 VP 裁决（工单 `WO-TR2-GAP-04`，`blocked_by: VP 裁决是否采纳 q4_0`）。另建 `WO-TR2-GAP-05`：`systemctl is-enabled strata` 实测为 **disabled**（单元未开机自启但当前 active），若实例被杀且未 enable，重启后生产不会自动恢复 —— 回滚校验目前只有 `is-active`，缺 `/api/health` 与 `engine.kv` 两项。
