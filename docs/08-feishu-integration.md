# SmartAG ↔ 飞书对接

## 已实现并验证

| 能力 | 实现 | 验证证据 |
|---|---|---|
| 进展摘要推送 | `src/integrations/feishu/bridge.py push` → OpenClaw 飞书通道 | 返回 `{"ok": true, "messageId": "om_x100b630075ed2cb0b3eb7c35f9a8793"}` |
| 评审议题推送 | `bridge.py request` | 同上通道 |
| 批复解析 | `approval_parser.py`（纯函数） | 8 测试；无 id / 无 verdict / 无 actor 一律拒绝 |
| 入站事件接收 | `inbound.py`（stdlib HTTP，Feishu 事件协议） | challenge 回显 ✓；明文事件 ✓；AES-256-CBC 加密事件 ✓；非法批复被拒且不写入 ✓ |
| 批复真源 | `data/verdict-registry.jsonl` | 每条含 orId/verdict/actor/ts/source/message_id |
| 手动批复 | `bridge.py manual <OR-ID> <Go\|No-Go> <actor> [理由]` | 走同一解析器，fail-closed |

## 为什么用 OpenClaw 而不是直连 Feishu API

直连测试结果：

```
auth: code=0 ok（tenant_access_token 取得成功）
send: HTTP 400 code=230001 "invalid receive_id"
chats: HTTP 400 code=99991672 需要 [im:chat:readonly, im:chat, ...] 权限
```

应用 `cli_a97eb73350781bb4` 缺少 chat 权限，且 bot 与总裁没有已建立的会话。OpenClaw 的 feishu 插件已经完成会话建立，所以**传输层复用 OpenClaw**，不重复造权限。

`feishu_client.py` 保留用于健康检查与后续权限补齐。

## 架构

```
SmartAG ──digest/request──> OpenClaw feishu channel ──> 总裁手机飞书
总裁回复 ──Feishu event──> inbound.py (:8401) ──parse──> verdict-registry.jsonl
```

批复格式：

```
【总裁令·批复 OR-SAG-001 Go】
批复 OR-SAG-003 No-Go 分档不可靠
OR-SAG-005 有条件，先补 outbox
```

## 需要你（或有应用管理权限的人）做的一步

入站要真实生效，必须在飞书开放平台把应用 `cli_a97eb73350781bb4` 的**请求地址**指向接收器。当前接收器只在 `127.0.0.1:8401`，需要暴露：

| 方式 | 可用性 | 说明 |
|---|---|---|
| Cloudflare Tunnel | `/usr/bin/cloudflared` 已装 | 最快，给一个公网 URL |
| 内网/反代 | 需现有网关 | 更安全 |

注册后事件格式已验证（challenge + 加密事件都能处理）。

**注意**：OpenClaw 已经占用该应用的 webhook（`webhookPath: /feishu/webhook`）。若入站走 OpenClaw，则 SmartAG 需要读 OpenClaw 的会话/事件，而不是自建接收器。两条路二选一，不能同时订阅同一应用的事件。

## 安全

- 凭据在 `data/feishu-config.json`，已加入 `.gitignore`
- 未硬编码任何 secret
- 入站 fail-closed：无法解析的批复拒绝并记录原因，不猜测

## 与不变量的关系

- **INV-4 演进须人控**：verdict 来自人（总裁/VP），不是执行者自证
- **INV-5 fail-closed**：解析失败一律拒绝
- **INV-3 真源版本化机读**：`verdict-registry.jsonl` 是机读真源，在 git 内

## 未做

- 手机直接访问面板（需 Tailscale / Tunnel，未配置）
- 卡片按钮（需要应用权限补齐）
- 入站真实上线（需要请求地址注册）
