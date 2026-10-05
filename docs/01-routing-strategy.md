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

## 待验证

经验校准表尚未完成（30 任务 × 3 后端）。跑完后：

```bash
python3 src/metrics/cog-calibrate.py
python3 src/metrics/cog-calibrate-report.py
```

输出「最便宜够用」表，替换上面的静态映射。
