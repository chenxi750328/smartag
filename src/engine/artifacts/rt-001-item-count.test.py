#!/usr/bin/env python3
"""rt-001 确定性测试（INV-4 注册门禁要求 tests 字段）。

用法: python3 src/engine/artifacts/rt-001-item-count.test.py
退出码: 0 全部通过 / 1 存在失败
"""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROG = HERE / "rt-001-item-count.py"

CASES = [
    # (payload, expected)
    ({"text": "- a\n- b\n- c", "max_items": 3}, {"pass": True, "count": 3}),
    ({"text": "- a\n- b\n- c\n- d", "max_items": 3}, {"pass": False, "count": 4}),
    ({"text": "1. a\n2. b", "max_items": 2}, {"pass": True, "count": 2}),
    ({"text": "a) x\nb) y", "max_items": 1}, {"pass": False, "count": 2}),
    ({"text": "", "max_items": 3}, {"pass": True, "count": 0}),
    ({"text": "plain line\nsecond line", "max_items": 2}, {"pass": True, "count": 2}),
    ({"text": "plain line\nsecond line\nthird", "max_items": 2}, {"pass": False, "count": 3}),
]


def main() -> int:
    fails = 0
    for i, (payload, expected) in enumerate(CASES, 1):
        r = subprocess.run([sys.executable, str(PROG), json.dumps(payload)],
                           capture_output=True, text=True, timeout=10)
        if r.returncode != 0:
            print(f"FAIL rt-001 case {i}: exit {r.returncode} {r.stderr.strip()}")
            fails += 1
            continue
        try:
            got = json.loads(r.stdout)
        except json.JSONDecodeError:
            print(f"FAIL rt-001 case {i}: not JSON: {r.stdout!r}")
            fails += 1
            continue
        if got != expected:
            print(f"FAIL rt-001 case {i}: got {got} expected {expected}")
            fails += 1
        else:
            print(f"PASS rt-001 case {i}: {got}")
    print(f"=== rt-001 tests: {len(CASES) - fails} PASS / {fails} FAIL ===")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
