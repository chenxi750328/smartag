#!/usr/bin/env python3
"""SmartAG 领域架构件门禁（按本件真实结构，不套 vcompany 关键词表）。

目标：submission/TR1-领域架构与运行时.md（argv 可覆盖）
判据：
  G1 5 层矩阵齐套：表内出现 L1..L5 各一行（本件用 vcompany 5 层模型，不是 L1–L4）
  G2 Adapter 接口表存在，且每行「同/异步」与「fail-closed」两列非空
  G3 数据流 / 控制流 / 配置边三轨各自出现（命名变体：数据面/控制面/管理面）
  G4 「已知偏离」或「缺口」段落存在（本件声明 L5 第 5 个对上接口须 CCB 登记）
  G5 显式留痕：若 IRuntimeAdapter / invokeAsync / runtime-invoke 三个 vcompany
     G-ARCH-L1 关键词 grep = 0 → WARN（不判 FAIL，不靠塞关键词转绿）
退出码 0 PASS / 1 FAIL。不裁决 verdict。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DOC = ROOT / "submission/TR1-领域架构与运行时.md"
VC_KEYWORDS = ["IRuntimeAdapter", "invokeAsync", "runtime-invoke"]
TRACKS = {
    "数据流": ["数据流", "数据面"],
    "控制流": ["控制流", "控制面"],
    "配置边": ["配置边", "配置面", "管理面", "管理流"],
}


def cells_of(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def main() -> int:
    doc = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DOC
    if not doc.is_file():
        print(f"FAIL arch-doc-sag: missing doc {doc}")
        return 1

    lines = doc.read_text(encoding="utf-8").splitlines()
    text = "\n".join(lines)
    fails: list[str] = []
    warns: list[str] = []
    notes: list[str] = []

    # ---------- G1 5 层矩阵 ----------
    layer_rows = {}
    for idx, line in enumerate(lines, start=1):
        m = re.match(r"^\|\s*\*{0,2}L([1-5])\b", line.strip())
        if m:
            layer_rows.setdefault(m.group(1), idx)
    missing_layers = [f"L{i}" for i in range(1, 6) if str(i) not in layer_rows]
    if missing_layers:
        fails.append(f"G1: 层矩阵缺行 {', '.join(missing_layers)}")
    notes.append(f"G1 层行: {', '.join(f'L{k}=L{v}' for k, v in sorted(layer_rows.items()))}")

    # ---------- G2 Adapter 接口表 ----------
    adapter_header = None
    for idx, line in enumerate(lines, start=1):
        if re.match(r"^\|\s*接口\s*\|", line.strip()):
            adapter_header = (idx, cells_of(line))
            break
    if adapter_header is None:
        fails.append("G2: 无 Adapter 接口表（表头应为「| 接口 | … |」）")
    else:
        hidx, header = adapter_header
        try:
            sync_idx = next(i for i, c in enumerate(header) if "同/异步" in c or "异步" in c)
            fc_idx = next(i for i, c in enumerate(header) if "fail-closed" in c.lower())
        except StopIteration:
            fails.append(f"G2 L{hidx}: 接口表缺「同/异步」或「fail-closed」列")
            sync_idx = fc_idx = None
        rows = 0
        for idx in range(hidx + 1, len(lines)):
            s = lines[idx].strip()
            if not s.startswith("|"):
                break
            if re.match(r"^\|[-\s|]+\|$", s):
                continue
            cells = cells_of(s)
            rows += 1
            if sync_idx is not None:
                if len(cells) <= sync_idx or not cells[sync_idx]:
                    fails.append(f"G2 L{idx}: 接口行「同/异步」列空")
            if fc_idx is not None:
                if len(cells) <= fc_idx or not cells[fc_idx]:
                    fails.append(f"G2 L{idx}: 接口行「fail-closed」列空")
        notes.append(f"G2 接口行数: {rows}")

    # ---------- G3 三轨 ----------
    for track, variants in TRACKS.items():
        hit = [v for v in variants if v in text]
        if not hit:
            fails.append(f"G3: 缺「{track}」轨（变体 {', '.join(variants)} 均未出现）")
        else:
            notes.append(f"G3 {track}: 命中 {hit[0]}")
    # 命名一致性留痕：标题三轨 vs 正文三轨
    head = next((l for l in lines if re.search(r"数据流\s*/\s*控制流\s*/\s*配置边", l)), None)
    body_tracks = [t for t in ("数据面", "控制面", "管理面") if t in text]
    if head and body_tracks and "配置边" not in text:
        warns.append("G3 WARN: 标题写「数据流/控制流/配置边」，正文实际写「数据面/控制面/管理面」"
                     "—— 第三轨命名不一致（配置边 vs 管理面），需作者澄清，不判 FAIL")

    # ---------- G4 已知偏离 / 缺口 ----------
    has_deviation = bool(re.search(r"已知偏离|已知偏差|缺口", text))
    has_ccb = bool(re.search(r"CCB", text))
    if not has_deviation:
        fails.append("G4: 无「已知偏离」或「缺口」段落")
    if has_deviation and not has_ccb:
        fails.append("G4: 有偏离/缺口段落但未提及 CCB 登记")
    notes.append(f"G4 偏离段落={has_deviation} CCB 登记声明={has_ccb}")

    # ---------- G5 显式留痕（不判 FAIL） ----------
    counts = {kw: text.count(kw) for kw in VC_KEYWORDS}
    if all(c == 0 for c in counts.values()):
        warns.append(
            "G5 WARN: vcompany G-ARCH-L1 关键词表（IRuntimeAdapter / invokeAsync / runtime-invoke）"
            "在本件 grep = 0。本件用的是 5 层模型（L1–L5）而非 L1–L4 视图，关键词表与本件结构不对应。"
            "需 VP/CCB 决定：改 gate 关键词表，还是本件补 L1–L4 视图。"
            "不判 FAIL，也不靠塞关键词转绿。"
        )
    else:
        notes.append(f"G5 关键词命中: {counts}")

    print(f"SmartAG arch-doc gate · {doc}")
    print(f"  G1 5 层矩阵齐套 -> {'PASS' if not any(f.startswith('G1') for f in fails) else 'FAIL'}")
    print(f"  G2 Adapter 接口表（同/异步 + fail-closed） -> {'PASS' if not any(f.startswith('G2') for f in fails) else 'FAIL'}")
    print(f"  G3 三轨齐套 -> {'PASS' if not any(f.startswith('G3') for f in fails) else 'FAIL'}")
    print(f"  G4 偏离/缺口段落 -> {'PASS' if not any(f.startswith('G4') for f in fails) else 'FAIL'}")
    print(f"  G5 vcompany 关键词留痕 -> WARN" if warns and any(w.startswith("G5") for w in warns) else "  G5 vcompany 关键词留痕 -> 命中")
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
    print(f"--- arch-doc-sag: {'PASS' if not fails else 'FAIL'} fails={len(fails)} warns={len(warns)}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
