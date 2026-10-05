# 过程回溯：坏 schema 为何引入、为何没人发现

对象：`route_advice` 工具注册用属性映射而非 JSON Schema，导致走 DeepSeek 官方 provider 的会话整轮失败。

## 1. 为什么引入而不自知

不是粗心，是**认知方式**问题：我写插件时是从「能跑」反推契约，而不是从契约正推实现。

git 历史显示同一类问题出现过三次，每次都是运行时失败后打补丁，从未泛化成门禁：

| 提交 | 症状 | 处理方式 |
|---|---|---|
| `b950c62` | 缺模块级 `export const inject=[tools,llm]` → `ctx.llm` 抛 without inject | 补 inject，未泛化 |
| `0c960b4` | `output.schema.type: "json"` 被 harness 拒绝 | 改成 `object`，未泛化 |
| `a1830b0` | `parameters` 写成属性映射 | **未察觉**，直到 DeepSeek 400 |

前两次是「harness 报错 → 我修」；第三次是「harness 不报错 → 我以为没问题」。

**关键机制**：坏 schema 只卡出境，不卡执行。

| 路径 | 用不用 schema | 结果 |
|---|---|---|
| 工具执行 | 只读 `args.task`，从不回头查 schema | 属性映射照样跑通 |
| 请求出境 | schema 作为 function 定义发给模型 | DeepSeek 严格校验 → 400，整轮失败 |

我所有测试都走执行路径。**没有一个测试能发现它**——这不是运气差，是测试设计结构性缺陷。

## 2. 开发过程遗漏了什么

| 遗漏 | 具体表现 | 已补 |
|---|---|---|
| **契约测试** | 没有断言注册后 `parameters` 是合法 JSON Schema | `test-contract.mjs`：断言 `type:"object"`、`properties` 对象、`required` 数组、属性不内联 `required` |
| **provider 矩阵验收** | 验收标准只写「工具能跑」，没写「在 strata 和 deepseek-official 都跑」 | 需补：同一工具在两个 provider 下请求成功 |
| **生效验证** | 14:22 磁盘改好，没重启 → 内存仍是旧代码 → 继续报 | 需补：改 host 插件后必须重启并验证 |
| **提交纪律** | 改动长期处于 `git status` 的 `M` 状态 | 回滚/重装/换机都会拿到坏写法 |
| **静默降级** | `llmTier` 失败记为 `heuristic-fallback`，未暴露「裁决支路拿不到 JSON」 | 未修。见 §4 |
| **真源覆盖** | `writeFileSync` 覆盖账本，重启截断历史 | 已修：回种 + `appendFileSync` |

## 3. 为什么 IPD 流程没发现

因为 SmartAG **没进 IPD**。没有门禁，就没有发现机制。

TR1 准入清单要求，SmartAG 全部未满足：

- `data/tr1-or-list.json` 九项字段 OR — 未提交（材料已产出，未走 gate）
- 需求分析 / 领域架构与运行时 / 方案备选与成本 / 编排竞争分析 — 未走评审
- `runtime-invoke-v1.schema.json` — 已产出，未过机判
- Workflow 反模式清单 §3 全勾 — 未做
- 评审记录（含 §4.4 QA 结论） — verdict 留空，未签
- 会议纪要 + `meeting-minutes-registry.jsonl` — 无
- 双 AG 讨论 + PO 会签 — 无
- QA 文档评审（陈正孤 `claude-agent`）+ `qa-defect-log.py` — 无
- `qa-baseline-run.py --tier ci` PASS — **未跑**
- delivery-scope 登记 — 已产出，未过 `qa-delivery-scope-check.py`

**`qa-baseline-run.py --tier ci` 正是这类问题的捕获机制**——它没跑，所以坏 schema 不会被机判发现。

更根本的：§15 禁止「评审 verdict 留空、撰写者不自签」。我写 TR1/TR2 并自己标注「已实现 15/31」——这就是自签。执行者、验证者、判定者是同一个 AG。

这正是总裁警告的模式：**编排器自己造假**。不是主观造假，而是结构上没有独立验证，于是「看起来正常」等于「正常」。

## 4. 一个被掩盖的结论可能是错的

工具首次调用返回：

```
"by":"heuristic-fallback","note":"llm adjudication failed: classifier returned no JSON"
```

「歧义时调本地 LLM 裁决」这条支路**拿不到可解析 JSON**，静默降级为启发式。

我此前得出的结论——「启发式 63.3%，启发式+LLM 裁决也是 63.3%，所以 LLM 裁决增加成本但不增加准确率」——**可能无效**：如果裁决支路根本没运行，那「加了裁决」和「没加裁决」是同一件事。

这条必须重测，不能继续引用。

## 5. 可复制的教训

1. **宽松后端掩盖契约违规**。本地 strata 不校验 function schema；换 DeepSeek 官方才炸。验收必须覆盖最严的 provider。
2. **执行路径 ≠ 出境路径**。测试只测执行，等于没测 schema。
3. **改文件 ≠ 生效**。`link:` 装法让文件改动立即可见，但进程内存仍是启动时那份。
4. **静默降级是质量黑洞**。降级要显式记录并计入缺陷，不能只写 note。
5. **真源不能被进程内存覆盖**。追加 + 版本，不整文件重写。
6. **没有独立验证的「已实现」不是已实现**。
