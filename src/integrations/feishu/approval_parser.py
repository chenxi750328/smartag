#!/usr/bin/env python3
"""批复解析：纯函数，fail-closed（INV-5）。

支持的格式：
  【总裁令·批复 OR-SAG-001 Go】
  批复 OR-SAG-001 No-Go 理由文本
  R-SAG-01: Go

未识别一律拒绝，不猜测。
"""
import re

VERDICTS = {"go": "Go", "no-go": "No-Go", "nog": "No-Go", "no": "No-Go",
            "有条件": "Conditional", "conditional": "Conditional"}

ID_RE = re.compile(r"\b((?:OR|R|WO|FT)-[A-Z0-9]+(?:-[A-Z0-9]+)*)\b")
VERDICT_RE = re.compile(r"\b(Go|No-Go|Conditional|有条件)\b", re.I)


def parse_approval(text, actor):
    """Return {ok, verdict, orId, actor, reason} — ok=False when unparseable."""
    if not isinstance(text, str) or not text.strip():
        return {"ok": False, "reason": "empty message"}
    if not actor:
        return {"ok": False, "reason": "missing actor (INV-4: 批复须有明确人)"}

    ids = ID_RE.findall(text)
    verdicts = VERDICT_RE.findall(text)
    if not ids:
        return {"ok": False, "reason": "no requirement id found"}
    if not verdicts:
        return {"ok": False, "reason": "no verdict token (Go/No-Go/Conditional) found"}
    if len(ids) > 1 and not any(k in text.lower() for k in ("批复", "approve", "verdict")):
        return {"ok": False, "reason": "ambiguous: multiple ids without 批复 marker"}

    return {
        "ok": True,
        "orId": ids[0],
        "verdict": VERDICTS[verdicts[0].lower()],
        "actor": actor,
        "reason": text.strip()[:200],
    }
