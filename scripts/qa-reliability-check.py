#!/usr/bin/env python3
"""TR1 可靠性件机械门禁（SmartAG 本地版，不借用 vcompany 门禁）。

目标：submission/TR1-可靠性异常与重试.md
判据（逐条机判，输出 PASS/FAIL + 计数）：
  G1 异常分类 E1-E5 五行齐套，每行「分类 / 触发 / 处置 / 证据」四列非空
  G2 状态机行存在且含 pending -> running 与 green / failed / retry_wait / failed_final / skipped
  G3 每条处置列中「重试」次数为可解析整数（<=2）；「不重试」记 0
  G4 证据列文件路径：以 /home/cx/vcompany/ 开头记 WARN（ROOT 硬编码，QA-TR1-001 同源），不判 FAIL

退出码 0 PASS / 1 FAIL。撰写者不裁决 verdict，只登记门禁状态。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "submission/TR1-可靠性异常与重试.md"
VC_PREFIX = "/home/cx/vcompany/"
PATH_RE = re.compile(r"[\w./-]+\.(?:jsonl|json|md|yaml|yml|py|log|sh|csv)")
EXPECTED_CODES = ["E1", "E2", "E3", "E4", "E5"]
MAX_RETRY = 2


def cells_of(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def norm_arrows(text: str) -> str:
    text = text.replace("→", "->").replace("↘", "->").replace("—", "-")
    return re.sub(r"\s*->\s*", "->", text)


def main() -> int:
    if len(sys.argv) > 1:
        doc = Path(sys.argv[1])
    else:
        doc = DOC
    if not doc.is_file():
        print(f"FAIL reliability: missing doc {doc}")
        return 1

    lines = doc.read_text(encoding="utf-8").splitlines()
    fails: list[str] = []
    warns: list[str] = []
    counts: dict[str, int] = {}

    # ---------- G1: E1-E5 分类表四列齐套 ----------
    table_rows = []
    for idx, line in enumerate(lines, start=1):
        if re.search(r"\|\s*\*\*E[1-5]\*\*", line):
            table_rows.append((idx, cells_of(line)))

    codes_found = []
    g1_rows_ok = 0
    for ln, cells in table_rows:
        code = ""
        m = re.search(r"\*\*(E[1-5])\*\*", lines[ln - 1])
        if m:
            code = m.group(1)
        codes_found.append(code)
        if len(cells) < 5:
            fails.append(f"G1 L{ln}: 行只有 {len(cells)} 列，需 4 列（分类/触发/处置/证据）")
            continue
        classification = f"{cells[0]} {cells[1]}".strip()
        trigger, action, evidence = cells[2], cells[3], cells[4]
        empty = [name for name, val in (("分类", classification), ("触发", trigger),
                                        ("处置", action), ("证据", evidence)) if not val]
        if empty:
            fails.append(f"G1 L{ln}: {code} 空列 = {', '.join(empty)}")
        else:
            g1_rows_ok += 1
    missing_codes = [c for c in EXPECTED_CODES if c not in codes_found]
    if missing_codes:
        fails.append(f"G1: 缺异常分类 {', '.join(missing_codes)}")
    counts["G1_rows_total"] = len(table_rows)
    counts["G1_rows_ok"] = g1_rows_ok
    counts["G1_codes_found"] = len(codes_found)

    # ---------- G2: 状态机 ----------
    sm_block = ""
    for idx, line in enumerate(lines, start=1):
        if re.match(r"^##\s*2\.", line):
            j = idx
            while j < len(lines) and not re.match(r"^##\s*\d+\.", lines[j]):
                sm_block += lines[j] + "\n"
                j += 1
            break
    sm = norm_arrows(sm_block)
    states = ["green", "failed", "retry_wait", "failed_final", "skipped"]
    g2_ok = True
    if "pending->running" not in sm:
        fails.append("G2: 状态机缺 'pending -> running' 行")
        g2_ok = False
    for st in states:
        if st not in sm:
            fails.append(f"G2: 状态机缺状态 {st}")
            g2_ok = False
    counts["G2_states_found"] = sum(1 for st in states if st in sm)
    counts["G2_ok"] = 1 if g2_ok else 0

    # ---------- G3: 重试次数可解析且 <=2 ----------
    g3_checked = 0
    for ln, cells in table_rows:
        if len(cells) < 4:
            continue
        action = cells[3]
        g3_checked += 1
        if re.search(r"不重试|不得重试|no retry", action, re.I):
            n = 0
        else:
            m = re.search(r"重试[^0-9]{0,8}(\d+)", action)
            if m:
                n = int(m.group(1))
            elif "重试" in action:
                fails.append(f"G3 L{ln}: 处置列含「重试」但次数不可解析：{action}")
                continue
            else:
                n = 0  # 无重试语义
        if n > MAX_RETRY:
            fails.append(f"G3 L{ln}: 重试次数 {n} > {MAX_RETRY}")
    counts["G3_rows_checked"] = g3_checked

    # ---------- G4: 证据路径 ----------
    g4_paths = 0
    for ln, cells in table_rows:
        if len(cells) < 5:
            continue
        evidence = cells[4]
        paths = PATH_RE.findall(evidence)
        if not paths:
            warns.append(f"G4 L{ln}: 证据列无文件路径（仅字段名/描述）：{evidence}")
            continue
        for p in paths:
            g4_paths += 1
            if p.startswith(VC_PREFIX) or "vcompany/" in p:
                warns.append(f"G4 L{ln}: 证据路径指向 vcompany 仓（ROOT 硬编码，QA-TR1-001 同源）：{p}")
            else:
                target = Path(p) if p.startswith("/") else ROOT / p
                if not target.is_file():
                    warns.append(f"G4 L{ln}: 证据路径不可解析（文件不存在）：{p}")
    counts["G4_paths_found"] = g4_paths

    # ---------- 输出 ----------
    print("TR1 reliability gate · submission/TR1-可靠性异常与重试.md")
    print(f"  G1 E1-E5 分类表: rows={len(table_rows)} ok={g1_rows_ok} codes={len(codes_found)}/5 "
          f"-> {'PASS' if not any(f.startswith('G1') for f in fails) else 'FAIL'}")
    print(f"  G2 状态机: states={counts['G2_states_found']}/5 -> {'PASS' if g2_ok else 'FAIL'}")
    print(f"  G3 重试次数可解析: rows={g3_checked} -> "
          f"{'PASS' if not any(f.startswith('G3') for f in fails) else 'FAIL'}")
    print(f"  G4 证据路径: paths={g4_paths} warns={len([w for w in warns if w.startswith('G4')])} (WARN 不判 FAIL)")

    if fails:
        print("FAIL detail:")
        for f in fails:
            print("  ", f)
    if warns:
        print("WARN detail:")
        for w in warns:
            print("  ", w)
    print(f"--- reliability-check: {'PASS' if not fails else 'FAIL'} "
          f"fails={len(fails)} warns={len(warns)}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
