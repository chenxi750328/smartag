#!/usr/bin/env python3
"""run-gate.py —— 执行一个门禁并把结果落格到 data/gate-results.jsonl（可复算、留痕）"""
import datetime, json, subprocess, sys

GATES = {
    "spec-verify-tr1-or": ["python3", "/home/cx/smartag/scripts/spec-verify-tr1-or.py"],
    "closure-stats": ["python3", "/home/cx/smartag/scripts/closure-stats.py"],
    "dual-ag-minutes-check": ["python3", "/home/cx/smartag/scripts/dual-ag-minutes-check.py"],
    "qa-bom-check": ["python3", "/home/cx/smartag/scripts/qa-bom-check.py"],
    "cog-acceptance": ["python3", "/home/cx/dptest/tools/run-cog-acceptance.py"],
    "qa-baseline-run": ["python3", "/home/cx/smartag/scripts/qa-baseline-run.py", "--tier", "ci"],
}

def main() -> int:
    name = sys.argv[1]
    if name not in GATES:
        print("unknown gate:", name); return 2
    p = subprocess.run(GATES[name], capture_output=True, timeout=120)
    out = (p.stdout + p.stderr).decode("utf-8", "replace")
    entry = {
        "gate": name,
        "command": " ".join(GATES[name]),
        "tier": "ci",
        "exit_code": p.returncode,
        "pass": p.returncode == 0,
        "output_excerpt": out[:600],
        "run_by_ag": "chenxiaojiu",
        "ts": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    with open("/home/cx/smartag/data/gate-results.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"gate {name}: rc={p.returncode} pass={p.returncode==0}")
    print(out[:400])
    return p.returncode

if __name__ == "__main__":
    raise SystemExit(main())
