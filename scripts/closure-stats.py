#!/usr/bin/env python3
"""评审批注闭环统计。

真源：
  /home/cx/dptest/reviews-site/data/annotations.jsonl  批注
  /home/cx/dptest/reviews-site/data/replies.jsonl      答复
  /home/cx/dptest/reviews-site/data/closes.jsonl       闭环事件（append-only）

规则：每条批注必须有 disposition + closure_evidence + verified_by_ag，
且 status=closed。高severity 未闭环 = FAIL。
"""
from __future__ import annotations

import json
import os
import urllib.parse
from pathlib import Path

DATA = Path(os.environ.get("REVIEWS_DATA", "/home/cx/dptest/reviews-site/data"))


def norm_doc(d):
    """复算缺陷 2026-10-09 23:52：annotations 存 URL 编码 doc（PLAN-%E7%9B%AE…），
    replies/closes 存解码后的 doc ⇒ 键不匹配，闭环计数假低。统一归一化。"""
    return urllib.parse.unquote(str(d or ""))


def rows(p: Path) -> list[dict]:
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def main() -> int:
    ann = rows(DATA / "annotations.jsonl")
    closes = rows(DATA / "closes.jsonl")
    replies = rows(DATA / "replies.jsonl")

    if not ann:
        print("FAIL 无批注真源")
        return 1

    by_target = {}
    for c in closes:
        key = (norm_doc(c.get("doc")), c.get("target") if c.get("target") is not None else c.get("seq"))
        by_target.setdefault(key, []).append(c)

    open_high = []
    open_total = 0
    closed = 0
    incomplete = []
    for a in ann:
        key = (norm_doc(a.get("doc")), a.get("seq"))
        cs = by_target.get(key, [])
        last = cs[-1] if cs else None
        # 只有显式 status=closed（或 action=close 且无 open 状态）才算闭环；
        # 缺省不视为闭环，避免「假绿」（校验 AG 已指出此风险）。
        # 复算纠正（qa-chenzhenggu 2026-10-09 23:59）：docstring 要求 disposition +
        # verified_by_ag，代码只检 closure_evidence+status ⇒ 注释与实现不一致。
        # 落格：三要素齐备才算闭环；缺 disposition/verified_by_ag 记为「签字缺口」。
        is_closed = bool(last) and last.get("closure_evidence") and (
            last.get("status") == "closed"
            or (last.get("action") == "close" and "status" not in last)
        )
        if is_closed and not (last.get("disposition") and last.get("verified_by_ag")):
            incomplete.append(a.get("seq"))
            is_closed = False
        if is_closed:
            closed += 1
        else:
            open_total += 1
            if a.get("severity") == "高":
                open_high.append(a.get("seq"))

    print(f"annotations={len(ann)} replies={len(replies)} closed={closed} open={open_total}")
    if incomplete:
        print(f"WARN 闭环落痕不完整（缺 disposition/verified_by_ag）: {incomplete}")
    if open_high:
        print(f"FAIL 高severity 未闭环: {open_high}")
        return 1
    if open_total:
        print(f"WARN {open_total} 条未闭环（非高severity）")
    print("PASS closure")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
