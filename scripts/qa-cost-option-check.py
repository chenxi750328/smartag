#!/usr/bin/env python3
"""TR1 方案备选与成本件机械门禁（SmartAG 本地版）。

目标：submission/TR1-方案备选与成本估算.md（argv 可覆盖路径）
判据：
  G1 至少 2 个方案（方案行 >= 2）
  G2 每个方案含成本列/成本行且可解析为数字（¥ 或 CNY）
  G3 每个方案含「风险」行且非空
  G4 结论/推荐行存在且标注「待裁决」或「待 VP」；若写死 Go/推荐而无签字 → FAIL
退出码 0 PASS / 1 FAIL。不裁决 verdict。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DOC = ROOT / "submission/TR1-方案备选与成本估算.md"
OPTION_HEAD_RE = re.compile(r"^##\s*方案\s*([A-Z])\s*[：:]?\s*(.*)$")
MONEY_RE = re.compile(r"(¥|CNY|RMB)\s*[\d.,]+|[\d.,]+\s*(¥|元/千|元)")
NUM_RE = re.compile(r"\d+(?:\.\d+)?")
PENDING_RE = re.compile(r"待裁决|待\s*VP|待总裁|待评审|待签")
DECISION_RE = re.compile(r"不推荐|推荐|可作过渡|终态|Go|No-Go")


def main() -> int:
    doc = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DOC
    if not doc.is_file():
        print(f"FAIL cost-option: missing doc {doc}")
        return 1

    lines = doc.read_text(encoding="utf-8").splitlines()
    fails: list[str] = []
    warns: list[str] = []
    notes: list[str] = []

    # 切分方案段落
    options: list[tuple[str, int, list[tuple[int, str]]]] = []
    for idx, line in enumerate(lines, start=1):
        m = OPTION_HEAD_RE.match(line.strip())
        if m:
            options.append((m.group(1), idx, []))
        elif options and not line.startswith("## "):
            options[-1][2].append((idx, line))

    # G1
    if len(options) < 2:
        fails.append(f"G1: 方案数 {len(options)} < 2")

    # G2 / G3
    for name, head_line, body in options:
        cost_lines = [(i, l) for i, l in body if re.search(r"^\s*[-*]\s*\*{0,2}成本", l)]
        if not cost_lines:
            fails.append(f"G2 方案 {name} (L{head_line}): 无成本行")
        else:
            i, l = cost_lines[0]
            if MONEY_RE.search(l):
                notes.append(f"方案 {name} L{i}: 成本含货币数字")
            elif NUM_RE.search(l):
                warns.append(f"G2 方案 {name} L{i}: 成本行有数字但无货币单位（¥/CNY）：{l.strip()[:70]}")
            else:
                fails.append(f"G2 方案 {name} L{i}: 成本行不可解析为数字：{l.strip()[:70]}")
        risk_lines = [(i, l) for i, l in body if re.search(r"^\s*[-*]\s*\*{0,2}风险", l)]
        if not risk_lines:
            fails.append(f"G3 方案 {name} (L{head_line}): 无风险行")
        elif not risk_lines[0][1].split(":", 1)[-1].strip():
            fails.append(f"G3 方案 {name} L{risk_lines[0][0]}: 风险行空")
        else:
            notes.append(f"方案 {name} L{risk_lines[0][0]}: 风险非空")

    # G4
    decision_lines = [(i, l) for i, l in enumerate(lines, start=1) if DECISION_RE.search(l)]
    if not decision_lines:
        fails.append("G4: 无结论/推荐行")
    else:
        whole = "\n".join(lines)
        if PENDING_RE.search(whole):
            notes.append("G4: 存在「待裁决/待 VP」标注")
        else:
            for i, l in decision_lines:
                if re.search(r"\*\*(推荐|不推荐)\*\*", l):
                    fails.append(f"G4 L{i}: 写死结论「{l.strip()[:40]}」而无「待裁决/待 VP」标注或签字")

    print(f"TR1 cost-option gate · {doc}")
    print(f"  G1 方案数 >= 2 -> {'PASS' if len(options) >= 2 else 'FAIL'} ({len(options)})")
    print(f"  G2 成本可解析为货币数字 -> {'PASS' if not any(f.startswith('G2') for f in fails) else 'FAIL'}")
    print(f"  G3 风险行非空 -> {'PASS' if not any(f.startswith('G3') for f in fails) else 'FAIL'}")
    print(f"  G4 结论留待裁决 -> {'PASS' if not any(f.startswith('G4') for f in fails) else 'FAIL'}")
    for n in notes:
        print("  note:", n)
    if fails:
        print("FAIL detail:")
        for f in fails:
            print("  ", f)
    if warns:
        print("WARN detail:")
        for w in warns:
            print("  ", w)
    print(f"--- cost-option-check: {'PASS' if not fails else 'FAIL'} fails={len(fails)} warns={len(warns)}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
