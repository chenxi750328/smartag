#!/usr/bin/env python3
"""qa-signature-check.py —— 缺陷记录署名完整性门禁。

总裁 2026-10-12 裁决 4：「按照责任把编制角色去重，整理。缺少署名的补上，找不到的返工重做。」

判据（可复验）：
  1. 每条缺陷记录必须有一条 record_type="verification" 的复核行。
  2. 复核席必须在能力注册表席位中（未登记席位署名 ⇒ 签字无效）。
  3. 复核席 ≠ 发现席（§15：不能自我质检）。
  4. 复核行须带 verdict 与 repro_exit（有实测证据，不是空签）。

真源：/home/cx/smartag/data/qa-defect-log.jsonl（append-only）
"""
from __future__ import annotations
import json
from pathlib import Path

LOG = Path("/home/cx/smartag/data/qa-defect-log.jsonl")
REGISTRY = Path("/home/cx/smartag/data/ag-capability-registry.json")


def rows(p):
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
    all_rows = rows(LOG)
    defects = [r for r in all_rows if r.get("record_type") != "verification"]
    verifs = {}
    for r in all_rows:
        if r.get("record_type") == "verification":
            verifs[r.get("defect_id")] = r

    reg = json.load(open(REGISTRY, encoding="utf-8"))
    entries = reg.get("entries") if isinstance(reg, dict) else reg
    seats = {e.get("ag") for e in entries if e.get("ag")}

    missing, unregistered, selfcheck, no_evidence = [], [], [], []
    for d in defects:
        did = d.get("defect_id")
        v = verifs.get(did)
        if not v:
            missing.append(did)
            continue
        if v.get("verified_by_ag") not in seats:
            unregistered.append((did, v.get("verified_by_ag")))
        if v.get("verified_by_ag") == d.get("found_by_ag"):
            selfcheck.append(did)
        if not v.get("verdict") or v.get("repro_exit") is None:
            no_evidence.append(did)

    print(f"defects={len(defects)} verifications={len(verifs)} "
          f"missing={len(missing)} unregistered={len(unregistered)} "
          f"selfcheck={len(selfcheck)} no_evidence={len(no_evidence)}")
    if missing:
        print(f"FAIL 缺复核署名: {missing}")
        return 1
    if unregistered:
        print(f"FAIL 复核席未登记: {unregistered}")
        return 1
    if selfcheck:
        print(f"FAIL 自我质检: {selfcheck}")
        return 1
    if no_evidence:
        print(f"FAIL 无实测证据: {no_evidence}")
        return 1
    print("PASS qa-signature-check")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
