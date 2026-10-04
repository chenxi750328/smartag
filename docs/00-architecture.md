# SmartAG 架构

## 三个正交轴

```
身份轴：AG = 能力域 + 所有权 + 质检责任        （不写死模型）
路由轴：任务 → 后端模型                        （由策略决定，可随负载/额度变化）
度量轴：决策 → 成本/延迟 → verdict → 返工率    （闭环）
```

现状问题：AG 定义文件里写死 `model:`，把身份与模型绑死。解耦后路由才能动态化。

## 数据流

```
建单 AG ──写 WO(tier, 验收标准)──► 路由策略
执行 AG ──委派──► 网关/插件 ──决策落账本──► 度量面板
质检 AG ──独立判定──► verdict ──► 返工率 ──► 策略调参
校验 AG ──核对 verdict 与验收原文──► 关闭
```

**建单 / 执行 / 质检 / 校验必须是不同主体。** 编排器自证「WO 检查通过」是已发生的真实事故。

## 组件

| 组件 | 作用 |
|---|---|
| `src/gateway/gateway.py` | Cursor 只有一个 OpenAI base URL，所以用网关做「一个 URL 多后端」；model id = 路由 |
| `src/router/` | DSH 插件：子代理面板显示 provider/model/contextWindow；`route_advice` 分档工具 |
| `src/metrics/` | 经验校准、盲评裁判、verdict 提取、WO 验收审计 |
| `site/` | 8300 面板：`/api/metrics`、`/api/routes`、`/api/verdicts` |

## 边界

度量工具**只读**被度量的项目。写操作只发生在本项目内。
