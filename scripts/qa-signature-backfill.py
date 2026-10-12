#!/usr/bin/env python3
"""qa-signature-backfill.py —— 总裁 2026-10-12 裁决 4「缺少署名的补上」的落格工具。

复算事实（2026-10-12）：/home/cx/smartag/data/qa-defect-log.jsonl 51 行
  - found_by_ag: ipd-qa-reviewer 50 / ipd-verifier 1（当时该席位未登记）
  - verified_by_ag: 40 行为空，10 行与 found_by_ag 相同 ⇒ 自我质检（违反 §15）

真源是 append-only，不能重写旧行。落格方式：追加 record_type="verification" 的复核行，
每条缺陷一条，署名独立复核席。旧行保持原样，审计可追溯。

用法: python3 scripts/qa-signature-backfill.py [--dry]
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path

LOG = Path("/home/cx/smartag/data/qa-defect-log.jsonl")
REVIEW = Path("/home/cx/dptest/reports/qa-verification-2026-10-12.jsonl")
REGISTRY = Path("/home/cx/smartag/data/ag-capability-registry.json")


def rows(p: Path):
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def main() -> int:
    dry = "--dry" in sys.argv
    defects = [r for r in rows(LOG) if r.get("record_type") != "verification"]
    reviews = {r["defect_id"]: r for r in rows(REVIEW)}
    reg = json.load(open(REGISTRY, encoding="utf-8"))
    entries = reg.get("entries") if isinstance(reg, dict) else reg
    seats = {e.get("ag") for e in entries if e.get("ag")}

    appended, skipped = [], []
    for d in defects:
        did = d.get("defect_id")
        rv = reviews.get(did)
        if not rv:
            skipped.append((did, "无独立复核记录"))
            continue
        verifier = rv.get("reviewer_seat")
        if verifier not in seats:
            skipped.append((did, f"复核席 {verifier} 未登记"))
            continue
        if verifier == d.get("found_by_ag"):
            skipped.append((did, "复核席=发现席（自我质检）"))
            continue
        appended.append({
            "record_type": "verification",
            "defect_id": did,
            "doc": d.get("doc"),
            "anchor": d.get("anchor"),
            "severity": d.get("severity"),
            "found_by_ag": d.get("found_by_ag"),
            "verified_by_ag": verifier,
            "verified_ts": rv.get("verified_ts") or time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "verdict": rv.get("verdict"),
            "state": rv.get("state"),
            "repro_command": rv.get("repro_command"),
            "repro_exit": rv.get("repro_exit"),
            "observed": str(rv.get("observed") or "")[:600],
            "rework": rv.get("rework") or "",
            "source_ledger": str(REVIEW),
        })

    if dry:
        print(f"[dry] 待追加 {len(appended)} 条复核行；跳过 {len(skipped)} 条")
        for s in skipped[:10]:
            print("  skip:", s)
        return 0

    with LOG.open("a", encoding="utf-8") as f:
        for r in appended:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"追加 {len(appended)} 条复核行；跳过 {len(skipped)} 条")
    for s in skipped:
        print("  skip:", s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
