#!/usr/bin/env python3
"""TR1 BOM 与契约门禁（SmartAG 本地版）。

目标：submission/TR1-BOM与契约.yaml（argv 可覆盖）
判据：
  G1 YAML 可解析（本件是 markdown 包裹的 fenced yaml；纯 YAML 解析失败时取 fenced 块）
  G2 每个条目含 id / type / status
  G3 status 取值 ∈ {delivered, planned, held, draft}
  G4 若存在 status: draft，必须同时存在待批准字段（approval/pendingApproval/approvedBy/待…批准）
退出码 0 PASS / 1 FAIL。不裁决 verdict。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DOC = ROOT / "submission/TR1-BOM与契约.yaml"
ALLOWED_STATUS = {"delivered", "planned", "held", "draft"}
APPROVAL_RE = re.compile(r"approval|pendingApproval|approvedBy|approver|待\s*(CCB|VP)?\s*批准|待批准", re.I)


def extract_yaml_blocks(text: str) -> list[tuple[int, str]]:
    blocks = []
    in_block = False
    start = 0
    buf: list[str] = []
    for idx, line in enumerate(text.splitlines(), start=1):
        if re.match(r"^\s*```yaml\s*$", line):
            in_block = True
            start = idx
            buf = []
        elif in_block and re.match(r"^\s*```\s*$", line):
            blocks.append((start, "\n".join(buf)))
            in_block = False
        elif in_block:
            buf.append(line)
    return blocks


def main() -> int:
    doc = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DOC
    if not doc.is_file():
        print(f"FAIL bom-check: missing doc {doc}")
        return 1

    text = doc.read_text(encoding="utf-8")
    lines = text.splitlines()
    fails: list[str] = []
    warns: list[str] = []
    notes: list[str] = []

    # ---------- G1 YAML 可解析 ----------
    import yaml
    parsed = None
    try:
        parsed = yaml.safe_load(text)
        notes.append("G1: 整文件按 YAML 解析成功")
    except Exception as e:
        blocks = extract_yaml_blocks(text)
        if not blocks:
            fails.append(f"G1: 文件不可解析为 YAML，且无 fenced yaml 块（{str(e)[:80]}）")
        else:
            ok = []
            for bstart, body in blocks:
                try:
                    ok.append((bstart, yaml.safe_load(body)))
                except Exception as e2:
                    fails.append(f"G1 L{bstart}: fenced yaml 块解析失败：{str(e2)[:80]}")
            if ok:
                parsed = ok[0][1]
                notes.append(f"G1: 整文件非纯 YAML（含 markdown 标题/表格），可解析 fenced yaml 块 {len(ok)} 个（起始行 {ok[0][0]}）")

    # ---------- G2 条目齐套 ----------
    items: list[dict] = []
    if isinstance(parsed, dict):
        for key in ("items", "bom", "components", "entries"):
            if isinstance(parsed.get(key), list):
                items = parsed[key]
                break
    if not items:
        fails.append("G2: 机读 BOM 条目不存在（parsed YAML 无 items/bom/components/entries 列表）")
        # 证据：BOM 段落内的 markdown 表格行（不可机判）
        bom_rows: list[tuple[int, list[str]]] = []
        in_bom = False
        for idx, line in enumerate(lines, start=1):
            s = line.strip()
            if re.match(r"^##\s*1\.\s*BOM", s):
                in_bom = True
                continue
            if in_bom and re.match(r"^##\s", s):
                break
            if in_bom and s.startswith("|") and not re.match(r"^\|[-\s|]+\|$", s) and "组件" not in s:
                bom_rows.append((idx, [c.strip() for c in s.strip().strip("|").split("|")]))
        warns.append(f"G2 WARN: BOM 以 markdown 表格存在（{len(bom_rows)} 行，§1 内），不可机判；"
                     f"需改为 YAML 条目列表（id/type/status）")
        for i, cells in bom_rows:
            if len(cells) >= 4:
                status = cells[3].replace("*", "").strip()
                if status and status.lower() not in ALLOWED_STATUS:
                    fails.append(f"G3 L{i}: BOM 状态「{status}」不在允许集 {sorted(ALLOWED_STATUS)}")
                if not cells[0]:
                    fails.append(f"G2 L{i}: BOM 行无组件 id")

    else:
        for n, it in enumerate(items, start=1):
            if not isinstance(it, dict):
                fails.append(f"G2 条目 #{n}: 非对象")
                continue
            for field in ("id", "type", "status"):
                if not it.get(field):
                    fails.append(f"G2 条目 #{n} ({it.get('id', '?')}): 缺 {field}")
            st = str(it.get("status", "")).lower()
            if st and st not in ALLOWED_STATUS:
                fails.append(f"G3 条目 #{n} ({it.get('id', '?')}): status={st} 不在允许集")

    # ---------- G4 draft 须有待批准字段 ----------
    draft_found = False
    for idx, line in enumerate(lines, start=1):
        m = re.search(r"^\s*status:\s*(draft|DRAFT)\b", line)
        if m:
            draft_found = True
            window = "\n".join(lines[max(0, idx - 6): idx + 8])
            if not APPROVAL_RE.search(window):
                fails.append(f"G4 L{idx}: status: draft 但无待批准字段（approval/pendingApproval/approvedBy/待…批准）")
            else:
                notes.append(f"G4 L{idx}: draft 有待批准留痕（{APPROVAL_RE.search(window).group(0)}）")
    if not draft_found:
        notes.append("G4: 无 status: draft 条目，判据不适用")

    print(f"TR1 BOM & contract gate · {doc}")
    print(f"  G1 YAML 可解析 -> {'PASS' if not any(f.startswith('G1') for f in fails) else 'FAIL'}")
    print(f"  G2 条目含 id/type/status -> {'PASS' if not any(f.startswith('G2') for f in fails) else 'FAIL'}")
    print(f"  G3 status 取值合法 -> {'PASS' if not any(f.startswith('G3') for f in fails) else 'FAIL'}")
    print(f"  G4 draft 须待批准 -> {'PASS' if not any(f.startswith('G4') for f in fails) else 'FAIL'}")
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
    print(f"--- bom-check: {'PASS' if not fails else 'FAIL'} fails={len(fails)} warns={len(warns)}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
