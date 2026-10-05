#!/usr/bin/env python3
"""SmartAG ↔ 飞书桥接：进展摘要推送 + 批复回读。

用法:
  python3 bridge.py digest            # 打印摘要（不发送）
  python3 bridge.py push              # 推送摘要到总裁飞书
  python3 bridge.py poll              # 拉取飞书消息，解析批复，写 verdict 真源
  python3 bridge.py request           # 推送待评审议题，请求批复
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from feishu_client import FeishuClient, FeishuError  # noqa: E402
from approval_parser import parse_approval  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
REGISTRY = os.path.join(ROOT, "data", "verdict-registry.jsonl")
SCOPE = os.path.join(ROOT, "submission", "delivery-scope.json")
CALIB = os.path.join(ROOT, "data", "calibration.jsonl")
DECISIONS = os.path.join(ROOT, "data", "routing-decisions.jsonl")


def _read_json(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_digest():
    scope = _read_json(SCOPE) or {"items": []}
    counts = {}
    for item in scope.get("items", []):
        counts[item.get("status", "unknown")] = counts.get(item.get("status", "unknown"), 0) + 1
    calib = 0
    if os.path.exists(CALIB):
        calib = sum(1 for line in open(CALIB, encoding="utf-8") if line.strip())
    decisions = 0
    if os.path.exists(DECISIONS):
        decisions = sum(1 for line in open(DECISIONS, encoding="utf-8") if line.strip())
    lines = [
        "**SmartAG 进展摘要**",
        "",
        "| 项 | 值 |",
        "|---|---|",
        "| delivered | %d |" % counts.get("delivered", 0),
        "| undelivered | %d |" % counts.get("undelivered", 0),
        "| held | %d |" % counts.get("held", 0),
        "| 校准样本 | %d |" % calib,
        "| 路由决策记录 | %d |" % decisions,
    ]
    gaps = [i["id"] for i in scope.get("items", []) if i.get("status") == "undelivered"]
    if gaps:
        lines.append("")
        lines.append("**未解决缺口**: " + ", ".join(gaps))
    return "\n".join(lines)


def build_request():
    ors = _read_json(os.path.join(ROOT, "submission", "tr1-or-list.json")) or {"ors": []}
    lines = ["**TR1 待评审议题（请逐条批复）**", ""]
    for o in ors.get("ors", []):
        lines.append("- `%s` %s — 回复 `批复 %s Go` / `批复 %s No-Go`" % (o["orId"], o["title"], o["orId"], o["orId"]))
    return "\n".join(lines)


def write_verdict(rec):
    with open(REGISTRY, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def push(client, text, title="SmartAG"):
    """自包含推送：应用 API（直发 → 建会话）→ 群 bot webhook 回退。"""
    target = client.config.get("target_user")
    errors = []
    if target:
        try:
            return {"ok": True, "via": "app-api-direct", "resp": client.send_card(target, title, text)}
        except FeishuError as e:
            errors.append(("direct", str(e)[:160]))
        try:
            chat = client.ensure_chat(target)
        except FeishuError as e:
            chat = None
            errors.append(("chat-create", str(e)[:160]))
        if chat:
            try:
                return {"ok": True, "via": "app-api-chat", "resp": client.send_to_chat(chat, text)}
            except FeishuError as e:
                errors.append(("chat", str(e)[:160]))
    if client.config.get("webhook_url"):
        try:
            return {"ok": True, "via": "group-bot-webhook", "resp": client.webhook_send(text)}
        except FeishuError as e:
            errors.append(("webhook", str(e)[:160]))
    return {"ok": False, "errors": dict(errors),
            "hint": "在飞书开放平台给应用 cli_a97eb73350781bb4 申请 im:chat（或 im:chat:create），"
                    "或在群里添加自定义 bot 并设置 FEISHU_WEBHOOK_URL"}


def manual_verdict(or_id, verdict, actor, reason=""):
    rec = parse_approval("批复 %s %s %s" % (or_id, verdict, reason), actor)
    rec["ts"] = int(time.time())
    rec["source"] = "manual"
    if rec["ok"]:
        write_verdict(rec)
    return rec


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    if cmd == "digest":
        print(build_digest())
        return 0
    if cmd == "manual":
        # manual <OR-ID> <Go|No-Go> <actor> [理由]
        if len(sys.argv) < 5:
            print("usage: bridge.py manual <OR-ID> <Go|No-Go> <actor> [reason]")
            return 1
        print(json.dumps(manual_verdict(sys.argv[2], sys.argv[3], sys.argv[4],
                                       " ".join(sys.argv[5:])), ensure_ascii=False))
        return 0
    try:
        client = FeishuClient()
    except FeishuError as e:
        print("config error:", e)
        return 2
    if cmd == "push":
        print(json.dumps(push(client, build_digest()), ensure_ascii=False))
    elif cmd == "request":
        print(json.dumps(push(client, build_request(), title="TR1 评审请求"), ensure_ascii=False))
    elif cmd == "probe":
        print(json.dumps(client.probe_permissions(), ensure_ascii=False, indent=1))
    elif cmd == "doctor":
        perms = client.probe_permissions()
        print(json.dumps({
            "auth": "ok",
            "target_user": client.config.get("target_user"),
            "webhook_configured": bool(client.config.get("webhook_url")),
            "permissions": perms,
            "blockers": [k for k, v in perms.items() if v != "ok"],
            "next_action": "给应用申请 im:chat（或 im:chat:create），或配置 FEISHU_WEBHOOK_URL",
        }, ensure_ascii=False, indent=1))
    elif cmd == "health":
        print(json.dumps({"ok": bool(client.config.get("app_id")),
                          "target": client.config.get("target_user"),
                          "webhook": bool(client.config.get("webhook_url"))}, ensure_ascii=False))
    else:
        print("unknown command", cmd)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
