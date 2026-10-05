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
from feishu_client import FeishuClient, FeishuError, CONFIG_FILE  # noqa: E402
from approval_parser import parse_approval  # noqa: E402
from openclaw_transport import send as openclaw_send, health as openclaw_health  # noqa: E402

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


def push(target, text):
    """通过 OpenClaw 飞书通道发送（已验证：返回 messageId）。"""
    return openclaw_send("feishu", "user:" + target, text)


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
        config = json.load(open(CONFIG_FILE, encoding="utf-8"))
    except Exception as e:
        print("config error:", e)
        return 2
    target = config.get("target_user")
    if not target:
        print("target_user 未设置")
        return 2
    if cmd == "push":
        print(json.dumps(push(target, build_digest()), ensure_ascii=False))
    elif cmd == "request":
        print(json.dumps(push(target, build_request()), ensure_ascii=False))
    elif cmd == "health":
        print(json.dumps(openclaw_health(), ensure_ascii=False)[:300])
    else:
        print("unknown command", cmd)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
