# 路由策略

## 核心原则

**分档不能从任务文本推断。** 实测：纯启发式 63.3%，加 LLM 裁决也是 63.3%。分档必须来自建单时写入的字段。

## 决策来源（优先级从高到低）

1. **WO 显式字段** `route.tier` / `route.backend`（建单时写入）
2. **能力标签映射**（`data/ag-capability-registry.json`：qa/probe/arch/dev/… → 默认档位）
3. **经验校准表**（跑完校准后写入 `data/cheapest-sufficient.json`）
4. **启发式兜底**（长度 + 关键词，准确率 63.3%，仅用于无标签任务）

## 后端映射

| 档位 | 后端 | 实测平均延迟 | 适用 |
|---|---|---|---|
| trivial | `local-flash-next`（Strata 本地） | 9.0 s | 探针、事实问答、单命令 |
| standard | `deepseek-flash` | 3.19 s | 有边界的多步任务 |
| complex | `deepseek-pro` | 7.45 s | 跨模块设计、长材料综合 |

注意：本地模型在小任务上比 flash 慢 2.8 倍。「尽量用本地算力」不是免费的，它是延迟代价换成本节省。

## 为什么本地仍值得用

- 无 API 费用
- 上下文 256K，数据不出本机
- 远端额度耗尽时的唯一可用路径（Cursor Ultra 额度 9 月底耗尽，10 月切 DeepSeek）

## 并发与资源互斥（总裁裁决 2026-10-06，可复算）

**N 是每个后端实例的并发会话上限**（一个进程 = 一个预算），不是按「本地/远端」笼统配置，也不是按模型名。

推导公式：

```
N_max = floor(实例聚合 tok/s 天花板 / 每会话最低可用 tok/s)
```

实测（重叠因子口径：Σ每请求延迟 / 墙钟；复算 `python3 /home/cx/dptest/tools/concurrency-overlap-probe.py --backend strata --n 4 --max-tokens 400`）：

| 后端实例 | 并发 1 聚合 tok/s | 并发 N 聚合 tok/s | 重叠因子 | 结论 |
|---|---|---|---|---|
| strata qwen3.8-flash-next-q2_0 | 101.45 | 4 → 77.45 | 2.38 | 真重叠，但天花板已被单请求用满 |
| ollama qwen3.8:27b-64k | 11.26 | 2 → 0（超时失败） | 2.00 | **默认 N = 1** |

**核心结论**：并发不增加容量，只分摊容量。每会话有效 tok/s = 天花板 / N。

**⚠ 天花板不是常数**：同一 Strata 实例空闲时 n=1 测到 101.45 tok/s；当 3–4 个会话同时挂在它上面时 n=1 只有 9.44 tok/s，n=3 聚合 18.34 tok/s（每会话 ~6.1 tok/s）。任何 N 上限设计必须以**当前实测活跃会话数下的有效 tok/s**为准，不能引用空闲时的天花板。复算端点 `http://127.0.0.1:8300/api/concurrency-budget`。

**资源互斥规则**：本机 Strata 与 27B llama-server **互斥** —— 约束是显存，不是内存。复算：

```bash
/usr/lib/wsl/lib/nvidia-smi --query-gpu=memory.total,memory.used,memory.free --format=csv
curl -s http://127.0.0.1:11434/api/ps
```

GPU 24,564 MiB；Strata 常驻 19,778 MiB（free 4,361 MiB）；`qwen3.8:27b-64k` 需 15,224 MiB VRAM。19,778 + 15,224 = 35,002 > 24,564 ⇒ 不能同时加载。派发层必须把两者当作两个互斥的本地实例，选一个常驻。

**探针范围限定到 Strata**；27B 不再跑并发探针，按并发 1 设计。

**当前缺口（实测）**：派发层没有 per-instance 并发计数与上限（复算 `grep -rcE 'active_sessions|concurrent_sessions|session_limit|SESSION_CAP|instance_concurrency' src/` = 0），也没有互斥选择策略（`grep -rcE 'mutex|exclusive|互斥' src/` = 0）。每会话 tok/s 下限数值需 VP 定；工单 `WO-TR2-GAP-01` / `WO-TR2-GAP-03`。

## 待验证

经验校准表尚未完成（30 任务 × 3 后端）。跑完后：

```bash
python3 src/metrics/cog-calibrate.py
python3 src/metrics/cog-calibrate-report.py
```

输出「最便宜够用」表，替换上面的静态映射。
