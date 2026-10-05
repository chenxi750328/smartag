# SmartAG ↔ 飞书对接（自实现，不依赖 OpenClaw）

## 代码

```
src/integrations/feishu/
  feishu_client.py     # 自包含客户端：auth / send_card / send_text / create_p2p_chat / webhook / probe
  approval_parser.py   # 纯函数批复解析，fail-closed
  inbound.py           # 飞书事件接收器（challenge 回显 + AES-256-CBC 解密）
  tunnel.py            # cloudflared 暴露辅助
  bridge.py            # digest / request / push / manual / probe / doctor
data/verdict-registry.jsonl   # 批复真源
```

65 测试通过。

## 实测状态

| 环节 | 状态 | 证据 |
|---|---|---|
| 应用认证 | ✅ 成功 | `tenant_access_token` code=0，token 长度 42 |
| 用户解析 | ✅ 成功 | `contact/v3/users/ou_7615...` → name 猪头沉，is_activated true |
| 直接发消息 | ❌ 被权限阻断 | `HTTP 400 code=230001 "invalid receive_id"`（open_id / user_id / union_id 三种都试过） |
| 建 p2p 会话 | ❌ 缺 scope | `code=99991672 需要 [im:chat, im:chat:create, im:chat:create_by_user]` |
| 列会话 | ❌ 缺 scope | `需要 [im:chat:readonly, im:chat, ...]` |
| 入站接收器 | ✅ 本地验证 | challenge 回显 ✓；明文事件 ✓；AES-256-CBC 加密事件 ✓；非法批复拒绝且不写入 ✓ |
| 入站公网暴露 | ❌ 未成功 | cloudflared quick tunnel 注册成功但返回 404（三次尝试，含 `--protocol http2`） |

## 为什么直接发送失败

应用 `cli_a97eb73350781bb4` 的权限集只有 contact 读取，没有 `im:chat`。bot 与总裁之间没有已建立的会话，而创建会话需要 `im:chat:create`。所以 `receive_id` 无法解析成可投递的会话。

这不是代码问题——认证与用户解析都成功，是权限边界。

## 两条可走的路（都需要一次人工操作）

**路 A：给应用补权限（推荐，最干净）**

飞书开放平台 → 应用 `cli_a97eb73350781bb4` → 权限 → 申请：
- `im:chat:create`（或 `im:chat`）
- `im:message:send_as_bot`

补后 `bridge.py push` 自动走 `create_p2p_chat` → `send_to_chat`，无需改代码。

**路 B：群自定义 bot webhook（零权限）**

在飞书群里添加自定义 bot → 复制 webhook URL → 设 `FEISHU_WEBHOOK_URL`。推送立即可用；入站仍需事件订阅。

## 入站上线步骤

1. 启动接收器：`python3 src/integrations/feishu/inbound.py --port 8401 --encrypt-key <key>`
2. 暴露公网：`python3 src/integrations/feishu/tunnel.py --verify`（quick tunnel 在本环境 404，需 named tunnel 或现有反代）
3. 飞书开放平台 → 事件订阅 → 请求地址填该 URL → 保存（平台会发 challenge，接收器已实现回显）
4. 订阅 `im.message.receive_v1`

批复格式：

```
【总裁令·批复 OR-SAG-001 Go】
批复 OR-SAG-003 No-Go 分档不可靠
OR-SAG-005 有条件，先补 outbox
```

## 诊断命令

```
python3 src/integrations/feishu/bridge.py doctor
```

输出当前权限、阻塞项、下一步动作。实测输出：

```json
{
 "auth": "ok",
 "target_user": "ou_7615289d8dc234f855bb0186d7b61afe",
 "webhook_configured": false,
 "blockers": ["im:chat:readonly", "im:message:send_as_bot"],
 "next_action": "给应用申请 im:chat（或 im:chat:create），或配置 FEISHU_WEBHOOK_URL"
}
```

## 安全

- 凭据在 `data/feishu-config.json`，已 `.gitignore`
- 未硬编码 secret
- 入站 fail-closed：无法解析的批复拒绝并记录原因，不猜测
- quick tunnel 是临时公网端点；生产需 named tunnel + 认证

## 与不变量的关系

- **INV-4 演进须人控**：verdict 来自人，不是执行者自证
- **INV-5 fail-closed**：解析失败一律拒绝
- **INV-3 真源版本化机读**：`verdict-registry.jsonl` 在 git 内
