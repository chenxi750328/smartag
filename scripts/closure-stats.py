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
import re
import urllib.parse
from pathlib import Path

DATA = Path(os.environ.get("REVIEWS_DATA", "/home/cx/dptest/reviews-site/data"))


def norm_doc(d):
    """复算缺陷 2026-10-09 23:52：annotations 存 URL 编码 doc（PLAN-%E7%9B%AE…），
    replies/closes 存解码后的 doc ⇒ 键不匹配，闭环计数假低。统一归一化。"""
    return urllib.parse.unquote(str(d or ""))


def norm_seat(s):
    """复算落格（2026-10-12 编制去重）：席位署名三套并存（注册表罗马字 / 账本中文带后缀 /
    git 身份），直接字符串比较会让「复核席 ≠ 答复作者」判据被同一人的不同写法绕过。"""
    s = str(s or "").strip().lower()
    s = re.sub(r"[（(][^）)]*[）)]", "", s)
    s = re.sub(r"^(主线|主干|支线|独立席|席)\s*[·.]\s*", "", s)
    s = s.replace("-", "").replace(" ", "").strip()
    s = re.sub(r"(qa|dev|ops|syseng|pm|po|vp|eng|te|flash)$", "", s)
    alias = {"陈小九": "chenxiaojiu", "qachenzhenggu": "chenzhenggu",
             "chenzhengqite": "chenzhengqi", "陈正孤": "chenzhenggu",
             "陈方瑟": "chenfangse", "陈正飞": "chenzhengfei",
             "陈正秋": "chenzhengqiu", "陈正齐": "chenzhengqi",
             "陈方源": "chenzhengluo"}
    return alias.get(s, s)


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
    review_gap = []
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
        # 总裁裁决（2026-10-12）：闭环主体 = 提出人确认 + 独立席复核 + 总裁审计。
        # 落格：闭环须 reviewed_by，且复核席 ≠ 答复作者、≠ 确认人；
        # 确认人须是提出人本人或总裁。缺任一 ⇒ 签字缺口，不算闭环。
        if is_closed:
            rv = str(last.get("reviewed_by") or "")
            signer = str(last.get("signed_by") or last.get("by") or "")
            proposer = str(last.get("proposer") or "")
            bad = []
            if not rv:
                bad.append("缺独立复核席")
            elif norm_seat(rv) == norm_seat(last.get("verified_by_ag")):
                bad.append("复核席=答复作者(自我质检)")
            elif norm_seat(rv) == norm_seat(signer):
                bad.append("复核席=确认人(自我质检)")
            if proposer and signer and norm_seat(signer) != norm_seat(proposer) and signer not in ("总裁", "陈菩提"):
                bad.append("确认人非提出人亦非总裁")
            if bad:
                incomplete.append(a.get("seq"))
                review_gap.append((a.get("seq"), bad))
                is_closed = False
        if is_closed:
            closed += 1
        else:
            open_total += 1
            if a.get("severity") == "高":
                open_high.append(a.get("seq"))

    print(f"annotations={len(ann)} replies={len(replies)} closed={closed} open={open_total}")
    if incomplete:
        print(f"WARN 闭环落痕不完整（缺 disposition/verified_by_ag/独立复核）: {incomplete}")
    if review_gap:
        print("复算复核缺口明细（总裁 2026-10-12 闭环口径）:")
        for seq, bad in review_gap:
            print(f"  seq {seq}: {'; '.join(bad)}")
    if open_high:
        print(f"FAIL 签字缺口: 高severity 未闭环（缺提出人/总裁确认或独立复核席）: {open_high}")
        return 1
    if open_total:
        print(f"WARN {open_total} 条未闭环（非高severity）")
    print("PASS closure")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
