#!/usr/bin/env python3
"""TR2 分解表机械门禁（SmartAG 本地版）。

目标：/home/cx/dptest/docs/ipd/TR2/02-FEATURE-SR-AR分解表.md（可传 argv 覆盖）
判据：
  G1 §0 声明的计数与表内实际行数一致（OR / FEATURE / SR / AR）
  G2 每条 SR 行含「验收标准」列且非空，且含可执行命令或数字（grep|python3|node|jq|exit|=|≥）
  G3 每条 AR 行含「归属 SR」且该 SR 存在于 SR 集合
  G4 无重复 SR 编号
退出码 0 PASS / 1 FAIL。不裁决 verdict。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

DEFAULT_DOC = Path("/home/cx/dptest/docs/ipd/TR2/02-FEATURE-SR-AR分解表.md")
EXEC_RE = re.compile(r"grep|python3|node|jq|exit|=|≥")
SR_RE = re.compile(r"\bSR-(\d{1,2})\b")
AR_RE = re.compile(r"\bAR-(\d{1,2})\b")
OR_RE = re.compile(r"\bOR-COG-(\d{3})\b")
FEAT_RE = re.compile(r"\bF-COG-(\d{1,2})\b")


def cells_of(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def main() -> int:
    doc = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DOC
    if not doc.is_file():
        print(f"FAIL tr2-decomp: missing doc {doc}")
        return 1

    lines = doc.read_text(encoding="utf-8").splitlines()
    fails: list[str] = []
    warns: list[str] = []
    notes: list[str] = []

    sr_rows: list[tuple[int, list[str]]] = []
    ar_rows: list[tuple[int, list[str]]] = []
    for idx, line in enumerate(lines, start=1):
        if re.match(r"^\|\s*\*\*SR-\d+\*\*", line):
            sr_rows.append((idx, cells_of(line)))
        elif re.match(r"^\|\s*\*\*AR-\d+\*\*", line):
            ar_rows.append((idx, cells_of(line)))

    or_ids = sorted({m.group(1) for line in lines for m in OR_RE.finditer(line)})
    feat_ids = sorted({m.group(1) for line in lines for m in FEAT_RE.finditer(line)})
    sr_ids = [m.group(1) for idx, line in enumerate(lines, start=1) for m in SR_RE.finditer(line)
              if re.match(r"^\|\s*\*\*SR-\d+\*\*", line)]
    ar_ids = [m.group(1) for line in lines for m in AR_RE.finditer(line)
              if re.match(r"^\|\s*\*\*AR-\d+\*\*", line)]
    sr_set = set(sr_ids)

    # ---------- G1 声明计数 vs 实际 ----------
    declared = None
    for idx, line in enumerate(lines, start=1):
        if line.lstrip().startswith(">"):   # 引文/口径修正注不算声明
            continue
        m = re.search(r"(\d+)\s*OR\s*/\s*(\d+)\s*FEATURE\s*/\s*(\d+)\s*SR\s*\+\s*(\d+)\s*AR", line)
        if m:
            declared = (idx, tuple(int(x) for x in m.groups()))
            break
    actual = (len(or_ids), len(feat_ids), len(sr_ids), len(ar_ids))
    if declared is None:
        fails.append("G1: 未找到 §0 声明计数行（无法机判）")
    else:
        dln, d = declared
        names = ["OR", "FEATURE", "SR", "AR"]
        for i in range(4):
            if d[i] != actual[i]:
                fails.append(f"G1 L{dln}: 声明 {names[i]}={d[i]}，实际 {actual[i]} 行")
        notes.append(f"实际计数 OR={actual[0]} FEATURE={actual[1]} SR={actual[2]} AR={actual[3]}")

    # §8 自检声明也须与实际一致（同一件内两处口径；引文/修正注不算声明）
    for idx, line in enumerate(lines, start=1):
        if line.lstrip().startswith(">"):
            continue
        m = re.search(r"(\d+)\s*条 SR\s*\+\s*(\d+)\s*条 AR", line)
        if m:
            if int(m.group(1)) != len(sr_ids) or int(m.group(2)) != len(ar_ids):
                fails.append(f"G1 L{idx}: §8 声明 {m.group(1)} SR + {m.group(2)} AR，实际 {len(sr_ids)} + {len(ar_ids)}")

    # ---------- G2 SR 验收列 ----------
    header_counts = []
    header_ok = False
    for idx, line in enumerate(lines, start=1):
        if re.match(r"^\|\s*ID\s*\|", line):
            header_counts.append((idx, len(cells_of(line))))
            if "验收" in line:
                header_ok = True
    if not header_ok:
        fails.append("G2: 分解表无含「验收」的列头（验收标准列不存在）")
    expected_cols = header_counts[0][1] if header_counts else 6

    g2_ok = 0
    for idx, cells in sr_rows:
        if len(cells) != expected_cols:
            fails.append(f"G2 L{idx}: SR 行列数 {len(cells)} != 表头 {expected_cols} 列"
                         f"（列内未转义的 | 破坏表格，验收列不可机判）")
            continue
        accept = cells[4]
        if not accept:
            fails.append(f"G2 L{idx}: 验收列空")
            continue
        if EXEC_RE.search(accept):
            g2_ok += 1
        elif re.search(r"\d+", accept):
            warns.append(f"G2 L{idx}: 验收列只有裸数字，无命令/比较符（判据不满足，登记 WARN）：{accept[:60]}")
        else:
            fails.append(f"G2 L{idx}: 验收列无可执行命令或数字：{accept[:60]}")
    notes.append(f"SR 验收列满足判据: {g2_ok}/{len(sr_rows)}")

    # ---------- G3 AR 归属（主判据 = 归属 SR；补充判据 = 归属 OR） ----------
    # 主判据按编排者口径：AR 行须含「归属 SR」且该 SR 存在于 SR 集合。
    # 2026-10-06 本判据曾被第三方改为「归属 OR」使 gate 转绿；质检 AG 恢复原判据，
    # OR 锚保留为补充检查，不替代 SR 锚。口径变更未留痕 → 记 QA-TR2-031。
    anchor_re = re.compile(r"\bOR-(?:COG-)?(\d{1,3})\b")
    or_norm = {i.lstrip("0") or "0" for i in or_ids}
    g3_sr_ok = 0
    g3_or_ok = 0
    for idx, cells in ar_rows:
        row_text = " ".join(cells)
        m = SR_RE.search(row_text)
        if not m:
            fails.append(f"G3 L{idx}: AR 行无「归属 SR」字段：{cells[0]}")
        elif m.group(1) not in sr_set:
            fails.append(f"G3 L{idx}: AR 归属 SR-{m.group(1)} 不在 SR 集合")
        else:
            g3_sr_ok += 1
        o = anchor_re.search(row_text)
        if o and o.group(1).lstrip("0") in or_norm:
            g3_or_ok += 1
        else:
            warns.append(f"G3 L{idx}: AR 行无有效 OR 锚（补充判据）：{cells[0]}")
    notes.append(f"AR 归属 SR 有效: {g3_sr_ok}/{len(ar_rows)}（主判据）")
    notes.append(f"AR 归属 OR 有效: {g3_or_ok}/{len(ar_rows)}（补充判据，不替代 SR 锚）")

    # ---------- G4 重复 SR 编号 ----------
    dup = sorted({s for s in sr_ids if sr_ids.count(s) > 1})
    if dup:
        fails.append(f"G4: 重复 SR 编号 {', '.join(dup)}")

    print("TR2 decomposition gate · 02-FEATURE-SR-AR分解表.md")
    print(f"  G1 计数一致性 -> {'PASS' if not any(f.startswith('G1') for f in fails) else 'FAIL'}")
    print(f"  G2 SR 验收列 -> {'PASS' if not any(f.startswith('G2') for f in fails) else 'FAIL'}")
    print(f"  G3 AR 归属 SR -> {'PASS' if not any(f.startswith('G3') for f in fails) else 'FAIL'}")
    print(f"  G4 无重复 SR -> {'PASS' if not any(f.startswith('G4') for f in fails) else 'FAIL'}")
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
    print(f"--- tr2-decomp-check: {'PASS' if not fails else 'FAIL'} fails={len(fails)} warns={len(warns)}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
