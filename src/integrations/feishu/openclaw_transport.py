#!/usr/bin/env python3
"""OpenClaw 作为飞书传输层（已验证可用，避免自建应用权限问题）。

验证：openclaw message send --channel feishu --target user:<open_id> -m ...
返回 messageId。
"""
import json
import subprocess

OPENCLAW_BIN = "openclaw"


def send(channel, target, text, timeout=40):
    cmd = [OPENCLAW_BIN, "message", "send", "--channel", channel,
           "--target", target, "-m", text, "--json"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        return {"ok": False, "error": p.stderr.strip()[:300] or p.stdout.strip()[:300]}
    try:
        out = json.loads(p.stdout[p.stdout.index("{"):])
    except Exception:
        return {"ok": False, "error": "unparsable response: " + p.stdout[:200]}
    return {"ok": bool(out.get("messageId") or (out.get("payload") or {}).get("ok")),
            "messageId": out.get("messageId"),
            "chatId": out.get("chatId")}


def health(channel="feishu"):
    p = subprocess.run([OPENCLAW_BIN, "status", "--json"], capture_output=True, text=True, timeout=30)
    return {"ok": p.returncode == 0, "raw": p.stdout[:400]}
