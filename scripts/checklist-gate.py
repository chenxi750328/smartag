#!/usr/bin/env python3
"""交付件质量检查单门禁：调用 dptest 的 gates.py，汇总判据结果。

真源：/home/cx/dptest/scripts/checklist/gates.py（单一实现，避免真源分裂）。
exit 1 当任一「可自动」判据 FAIL。人工判据不阻断，只报告。
"""
from __future__ import annotations
import subprocess, sys

GATES = "/home/cx/dptest/scripts/checklist/gates.py"

def main() -> int:
    r = subprocess.run([sys.executable, GATES, "--all"], capture_output=True, text=True, timeout=240)
    out = (r.stdout or r.stderr).strip()
    lines = [l for l in out.splitlines() if l.strip()]
    fails = [l for l in lines if "\tFAIL" in l]
    print(f"checklist gates={len(lines)} fail={len(fails)}")
    for l in fails[:12]:
        print("  FAIL", l.split("\t")[0], "|", l.split("\t")[-1][:120])
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(main())
