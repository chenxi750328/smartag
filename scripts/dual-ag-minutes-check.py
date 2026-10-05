#!/usr/bin/env python3
"""双 AG 讨论 + PO 会签齐套检查。

规则：会议纪要中每个议题必须有
  - 结论（非空、非占位）
  - 签字（非空）
  - 双 AG 讨论：AG B 列非空且「收敛」非空
缺任一 = FAIL。本脚本不裁决 Go/No-Go，只报告齐套性。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MINUTES = ROOT / "submission" / "TR1-会议纪要与双AG讨论.md"

PLACEHOLDER = re.compile(r"_{2,}|待|______")


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def main() -> int:
    if not MINUTES.is_file():
        print("FAIL missing TR1-会议纪要与双AG讨论.md")
        return 1

    text = MINUTES.read_text(encoding="utf-8")
    issues = []

    # 议题表：M# | 议题 | 证据 | 需出席 | 结论 | 签字
    for line in text.splitlines():
        if line.strip().startswith("| M"):
            c = cells(line)
            if len(c) >= 6:
                if PLACEHOLDER.search(c[4]):
                    issues.append(f"议题 {c[0]} 结论未填")
                if PLACEHOLDER.search(c[5]):
                    issues.append(f"议题 {c[0]} 签字未填")

    # 双 AG 表：议题 | AG A | AG B | 分歧 | 收敛
    for line in text.splitlines():
        if line.strip().startswith("| M") and len(cells(line)) == 5:
            c = cells(line)
            if PLACEHOLDER.search(c[2]):
                issues.append(f"议题 {c[0]} 独立 AG 未复核")
            if PLACEHOLDER.search(c[4]):
                issues.append(f"议题 {c[0]} 未收敛")

    # PO 会签表
    for line in text.splitlines():
        if line.strip().startswith("| M") and len(cells(line)) == 4:
            c = cells(line)
            if PLACEHOLDER.search(c[1]) or PLACEHOLDER.search(c[2]):
                issues.append(f"议题 {c[0]} PO 会签未填")

    if issues:
        print("FAIL dual-ag-minutes:")
        for i in issues:
            print("  ", i)
        return 1

    print("PASS dual-ag-minutes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
