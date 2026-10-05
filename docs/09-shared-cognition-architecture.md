# 认知层架构：IM 端会话与桌面端会话共享认知

## 需求表述

> IM 端（飞书/微信/Telegram）的会话与电脑端（DSH 桌面会话）的会话需要共享认知。新增插件必须从架构上支持，而不是从功能上支持。

## 核心架构原则

**认知不在会话内，在真源。**

会话是执行实例，不是认知容器。任何端（IM、桌面、CLI）的会话都是同一认知真源的读写者。

vcompany 已有同构模式可参照（`VC-V1-架构设计.md` §模板/草稿跨通道共享）：

> WO 模板库 `data/wo-templates/` 单一真源；草稿 `data/wo-drafts/` 跨通道，**不绑特定 session**

认知同理：**不绑 session**。

## 接口定义

| 操作 | 语义 | 约束 |
|---|---|---|
| `cognition.read(scope, query)` | 语义唤起注入 | 同步；真源不可用 → 降级不静默 |
| `cognition.write(record)` | 认知沉淀 | 追加，不覆盖；带 actor/channel/ts |
| `cognition.evict(scope, budget)` | 遗忘淘汰与预算 | 预算封顶（F-COG-03） |

每条记录字段：

```json
{
  "id": "cog-<uuid>",
  "scope": {"projectId": "...", "activityId": "...", "taskId": "..."},
  "actor": "<AG 或人>",
  "channel": "desktop|feishu|wecom|cli",
  "content": "...",
  "ts": 1791181755,
  "source": "session|im|manual",
  "version": 3
}
```

`actor` + `channel` 是归因字段，与 UsageEvent 的 `actor`/`channel` 同源（DFX §3）。

## 插件必须满足的架构约束

1. **不得自建认知 store**。进程内存 Map、插件私有 JSON 文件都算自建。
2. **必须走同一真源接口**读写，不能把认知写在会话 context 里。
3. **必须带归因字段**：actor / channel / ts / source。没有归因的认知无法审计。
4. **必须处理并发写**（F-COG-07 共享数据并发写安全）。追加 + 版本号，不能整文件覆盖。
5. **必须可降级**：真源不可用时显式报错或降级，不能静默吞掉。

违反任一条 = 该插件在架构上不支持共享认知，即使功能上能聊天。

## 当前实测：我自己的插件违反了两条

| 违反 | 证据 | 后果 |
|---|---|---|
| 真源被进程内存覆盖 | `const decisions = []` + `fs.writeFileSync(DECISIONS_FILE, decisions.map(...))` | 重启后历史决策被截断。实测 `routing-decisions.jsonl` 现为 **0 行**，git 里只有 2 行 |
| 认知放在内存 Map | `const tierCache = new Map()` | 重启即失，跨会话不可见 |

已修：启动回种 + 追加写（`appendFileSync`）。`tierCache` 明确定位为缓存而非真源。

**这意味着我之前引用的「决策账本」基本是空的**——度量基础设施没有真正积累数据。这一点必须承认。

## 与 COG（已到 TR2）的映射

| COG FEATURE | 本需求对应 |
|---|---|
| F-COG-01 自动认知沉淀 | `cognition.write` |
| F-COG-02 语义唤起注入 | `cognition.read` |
| F-COG-03 遗忘淘汰与预算 | `cognition.evict` |
| F-COG-04 loop 内生效与降级 | 注入发生在 loop 前 |
| F-COG-06 配置与职责分工 | 插件 vs 认知层的边界 |
| F-COG-07 共享数据并发写安全 | 追加 + 版本 |

SmartAG 不实现认知层，只消费接口（OR-SAG-002 已改为此口径）。

## 验收标准（可测）

1. IM 端写入一条认知 → 桌面端下一轮读到，内容一致
2. 同一认知条目在两个会话读取结果恒等
3. 服务重启后认知不丢（真源持久）
4. 插件目录内无私有认知文件（静态检查）
5. 并发写入 10 条不丢不重
6. 真源不可用时显式降级，不静默

## 现实约束

DSH 0.2 **没有 cognition service**。四篇架构文档未定义记忆接口。所以：

- 短期：插件走 `data/cognition/*.jsonl` 文件真源（版本化、追加、带归因）
- 中期：CCB 定义 `cognition` 接口，插件走 ctx 注入
- 插件接入前必须先定接口，否则每个插件自建一套认知——正是「架构上不支持」

## 对 `dsh-feishu-assistant` 的判断

它把 IM 请求路由到**指定的一条 DSH 会话**，串行队列，结果回卡片。这个设计：

- ✅ 符合「单一执行实例」
- ❌ 未定义认知真源接口——它没有 `cognition` 读写，认知只存在于那条会话的 context
- 结论：**功能上可用，架构上不满足共享认知需求**。要满足，需要插件侧增加真源读写，或 DSH 侧提供 cognition service 供插件调用
