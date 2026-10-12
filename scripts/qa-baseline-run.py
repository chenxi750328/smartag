#!/usr/bin/env python3
"""SmartAG QA 门禁基线（本地版）。

跑 SmartAG 自己的材料，不借用 vcompany 门禁 —— vcompany 门禁 ROOT 硬编码，
对 SmartAG 材料无效（QA-TR1-001）。

tier: ci | tr1
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATES = [
    ("TR1-OR", "scripts/spec-verify-tr1-or.py"),
    ("DELIVERY-SCOPE", "scripts/qa-delivery-scope-check.py"),
    ("RUNTIME-SCHEMA", "scripts/verify-runtime-schema.py"),
    ("ARCH-DOC-COG", "scripts/qa-arch-doc-cog.py"),
    ("ARCH-DOC-SAG", "scripts/qa-arch-doc-sag.py"),
    ("BOM", "scripts/qa-bom-check.py"),
    ("MINUTES", "scripts/dual-ag-minutes-check.py"),
    ("TESTS", None),
    ("CLOSURE", "scripts/closure-stats.py"),
    ("QA-SIGNATURE", "scripts/qa-signature-check.py"),
    ("CHECKLIST", "scripts/checklist-gate.py"),
    ("RELIABILITY", "scripts/qa-reliability-check.py"),
    ("TR2-DECOMP", "scripts/qa-tr2-decomp-check.py"),
    ("REQ-ANALYSIS", "scripts/qa-req-analysis-check.py"),
    ("COST-OPTION", "scripts/qa-cost-option-check.py"),
]


def run(label, script):
    if script is None:
        r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                           cwd=str(ROOT), capture_output=True, text=True)
        out = (r.stdout or r.stderr).strip().splitlines()
        return label, r.returncode == 0, out[-1] if out else ""
    sp = ROOT / script
    if not sp.is_file():
        return label, False, f"missing gate {script}"
    r = subprocess.run([sys.executable, str(sp)], cwd=str(ROOT), capture_output=True, text=True)
    out = (r.stdout or r.stderr).strip().splitlines()
    return label, r.returncode == 0, out[-1] if out else ""


def main() -> int:
    tier = "ci"
    if len(sys.argv) > 2 and sys.argv[2] in ("ci", "tr1"):
        tier = sys.argv[2]

    failed = 0
    results = []
    for label, script in GATES:
        res = run(label, script)
        ok, detail = res[1], res[2]
        results.append((label, ok, detail))
        if not ok:
            failed += 1
        print(f"{'PASS' if ok else 'FAIL'} {label}: {detail}")

    print(f"tier={tier} gates={len(results)} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
