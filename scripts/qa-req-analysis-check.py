#!/usr/bin/env python3
"""TR1 需求分析件机械门禁（SmartAG 本地版）。

目标：submission/TR1-需求分析.md（argv 可覆盖路径）
判据：
  G1 每条需求行含「验收」列，且该列含可执行命令或数字（grep|python3|node|jq|exit|=|≥）
  G2 每条需求行含「来源 OR」锚，且锚存在于 submission/tr1-or-list.json 的 OR id 集合
  G3 无需求行验收列为空或占位符（______ / TBD / 待定义 / 待定）
  G4 验收列内若含 jq 表达式，出现 `unique == .` 记 FAIL（该式不成立，已勘误）
退出码 0 PASS / 1 FAIL。不裁决 verdict。
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DOC = ROOT / "submission/TR1-需求分析.md"
OR_SOURCE = ROOT / "submission/tr1-or-list.json"
# EXEC_RE 必须与检查单 REQ-04 / gates.py 同一集合，否则同一判据两套口径。
EXEC_RE = re.compile(r"grep|python3|node|jq|exit|=|≥|pytest")
PLACEHOLDER_RE = re.compile(r"_{4,}|\bTBD\b|待定义|待定|待补充")
BAD_JQ_RE = re.compile(r"unique\s*==\s*\.")
OR_ANCHOR_RE = re.compile(r"\bOR-[A-Z]{2,4}-\d{3}\b")


def cells_of(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def main() -> int:
    doc = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DOC
    # OR 真源可覆盖：检查单对象是 dptest 件时须显式指向其 ors.json，
    # 否则默认 PASS 的是 smartag submission 件，不是检查单判据对象。
    or_src = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(os.environ.get("OR_SOURCE", OR_SOURCE))
    if not doc.is_file():
        print(f"FAIL req-analysis: missing doc {doc}")
        return 1

    lines = doc.read_text(encoding="utf-8").splitlines()
    fails: list[str] = []
    warns: list[str] = []
    notes: list[str] = []

    if or_src.is_file():
        or_ids = {o["orId"] for o in json.loads(or_src.read_text(encoding="utf-8")).get("ors", [])}
        notes.append(f"G2 OR 真源: {or_src} ({len(or_ids)} 条)")
    else:
        or_ids = set()
        fails.append(f"G2: OR 真源不存在 {OR_SOURCE}")

    # 需求行 = 表头为「OR|需求|验收…」或「ID|需求|验收标准…」的表格内的行
    req_rows: list[tuple[int, list[str], int]] = []
    in_table = False
    accept_idx = 2
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if re.match(r"^\|\s*(OR|ID)\s*\|", stripped):
            header = cells_of(stripped)
            ai = next((i for i, c in enumerate(header) if "验收" in c), None)
            if ai is None:
                warns.append(f"G1 L{idx}: 表头无「验收」列，该表不计为需求表：{stripped[:60]}")
                in_table = False
                continue
            in_table = True
            accept_idx = ai
            continue
        if not stripped.startswith("|"):
            in_table = False
            continue
        if re.match(r"^\|[-\s|]+\|$", stripped):
            continue
        if in_table:
            cells = cells_of(stripped)
            if re.match(r"^\*{0,2}(OR|R)-[A-Z]{2,4}-?\d", cells[0].replace("*", "")):
                req_rows.append((idx, cells, accept_idx))

    if not req_rows:
        fails.append("G1: 未找到需求行（无含 OR/ID 锚的需求表）")

    g1_ok = 0
    g2_ok = 0
    g4_checked = 0
    for idx, cells, aidx in req_rows:
        anchor = OR_ANCHOR_RE.search(" ".join(cells))
        accept = cells[aidx] if len(cells) > aidx else ""
        if not accept:
            fails.append(f"G1 L{idx}: 验收列缺失或空（列数 {len(cells)}）")
        elif PLACEHOLDER_RE.search(accept):
            fails.append(f"G3 L{idx}: 验收列含占位符：{accept[:60]}")
        elif EXEC_RE.search(accept):
            g1_ok += 1
        else:
            fails.append(f"G1 L{idx}: 验收列无可执行命令或数字：{accept[:70]}")
        if BAD_JQ_RE.search(accept):
            g4_checked += 1
            fails.append(f"G4 L{idx}: 验收列含不成立的 jq 式 `unique == .`：{accept[:70]}")
        if anchor and anchor.group(0) in or_ids:
            g2_ok += 1
        elif anchor:
            fails.append(f"G2 L{idx}: OR 锚 {anchor.group(0)} 不在 tr1-or-list.json 集合")
        else:
            fails.append(f"G2 L{idx}: 需求行无来源 OR 锚")

    notes.append(f"需求行={len(req_rows)} 验收列可机械重新验证={g1_ok} OR 锚有效={g2_ok} jq 式检查={g4_checked}")
    notes.append(f"OR 真源集合={len(or_ids)}")

    print(f"TR1 requirement-analysis gate · {doc}")
    print(f"  G1 验收列可机械重新验证 -> {'PASS' if not any(f.startswith('G1') for f in fails) else 'FAIL'}")
    print(f"  G2 OR 锚齐套 -> {'PASS' if not any(f.startswith('G2') for f in fails) else 'FAIL'}")
    print(f"  G3 无占位符 -> {'PASS' if not any(f.startswith('G3') for f in fails) else 'FAIL'}")
    print(f"  G4 jq 式合法 -> {'PASS' if not any(f.startswith('G4') for f in fails) else 'FAIL'}")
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
    print(f"--- req-analysis-check: {'PASS' if not fails else 'FAIL'} fails={len(fails)} warns={len(warns)}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
