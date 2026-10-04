# 度量方法：如何判断路由策略的好坏

## 目标函数

```
min (成本 + 延迟)  subject to  质量 ≥ 阈值
```

没有质量阈值，"优化成本"毫无意义——便宜模型输出错误，返工成本更高。

## 三层信号

### L0 成本/延迟（自动采集）

网关每个请求落 JSONL：

```json
{"ts":..., "wo_id":"R-COG-19", "requested_model":"vc-auto", "route":"deepseek-flash",
 "tier":"standard", "tier_by":"llm", "kind":"remote", "latency_s":3.4,
 "input_tokens":58, "output_tokens":40}
```

指标：每任务成本、本地占比、平均延迟、升级率、换路率。

### L1 质量（需要 verdict）

**关键发现：verdict 已经存在，只是没结构化。** 在 git 提交信息里：

```
[WO-DEV-NEURO-F7-PERF] dispatch-check: exec PASS
[WO-DEV-NEURO-F7-PERF] dispatch-check: exec FAIL
```

提取后：

| WO | pass | fail | 返工率 |
|---|---|---|---|
| WO-DEV-NEURO-F7-PERF | 1 | 4 | 80% |
| WO-DEV-NEURO-F7-PL-FC | 2 | 3 | 60% |
| WO-DEV-B06-DELIVERY-AGENTS-MD-COVERAGE-01 | 1 | 0 | 0% |

**核心指标：每条被接受 WO 的成本 = 总成本 ÷ pass 数。** 这个指标同时捕捉「选错模型导致返工」和「选贵模型导致浪费」。

### L2 分档器准确率（需要经验校准）

## 经验校准（总裁方法）

同一任务跑三个后端，比较结果：

```
trivial    = 本地通过验收标准
standard   = 本地不通过，flash 通过
complex    = 只有 pro 通过
```

**问题**：多数任务没有可机械验证的约束（实测 15 条里只有 4 条）。

**解法：成对盲评**（`src/metrics/cog-judge.py`）

- 同一任务两个后端输出，随机 A/B 顺序
- **交叉裁判**避免自偏好：local vs flash 由 pro 评；flash vs pro 由 local 评；local vs pro 由 flash 评
- **顺序交换跑两次**，两次一致才算有效；不一致即裁判噪声
- 裁判被要求先列各自缺陷再给结论，明确「长不等于好」

## 已证伪的路线

用文本长度/关键词分档，或加 LLM 裁决：

| 方法 | 准确率 | 成本 |
|---|---|---|
| 纯启发式（长度+关键词） | 63.3% | 0 |
| 启发式 + 本地 LLM 裁决 | 63.3% | 50% 额外调用 |

**结论：分档不能从任务文本推断。** 它必须来自建单时写入的类型标签与验收标准。

## 改进闭环

1. 建单时强制写 `tier` + 验收标准（非 draft 的 WO 必须有 verification 且含 command + expect）
2. 每次路由决策落账本（含 wo_id）
3. 每周算：每条被接受 WO 的成本、返工率、本地占比
4. 用经验校准表替换静态映射
5. 误判时显式覆盖，并记录覆盖原因
