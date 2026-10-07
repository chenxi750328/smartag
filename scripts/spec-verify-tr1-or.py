#!/usr/bin/env python3
"""TR1 OR 齐套校验（SmartAG 本地版）。

检查：
1. 九项字段齐套（TR1-OR模版_V1 §必填字段）
2. 每条 OR 至少一个 FT 行为锚（§14.0 禁止只加 OR 不补 FT）
3. 验收用例可机械执行（含数字 / 文件路径 / 命令 / grep 可得字段）
4. OR 编号与 TR2 分解表映射一致（追溯链）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OR_FILE = ROOT / "submission" / "tr1-or-list.json"
COG_OR_FILE = Path("/home/cx/dptest/docs/ipd/TR1/ors.json")
DECOMP = ROOT / "docs" / "06-TR2-decomposition.md"
DECOMP_COG = Path("/home/cx/dptest/docs/ipd/TR2/02-FEATURE-SR-AR分解表.md")

NINE = ["title", "description", "value", "customerAndScenarios",
        "acceptanceCases", "specConstraints", "submittedBy",
        "submittedAt", "dueAt"]

MECH = re.compile(r"[0-9]|grep|\.py|\.json|\.jsonl|\.md|wc|exit|==|>=|<=|命令|返回|输出")


def main() -> int:
    if not OR_FILE.is_file():
        print("FAIL missing submission/tr1-or-list.json")
        return 1

    data = json.loads(OR_FILE.read_text(encoding="utf-8"))
    ors = data.get("ors", [])
    issues: list[str] = []

    # 合并口径（2026-10-07 总裁指令：SmartAG 与 COG 需求合并，门禁须覆盖全集）
    if COG_OR_FILE.is_file():
        cog = json.loads(COG_OR_FILE.read_text(encoding="utf-8")).get("ors", [])
        ors = ors + cog
    else:
        issues.append("COG OR 真源不存在：docs/ipd/TR1/ors.json（合并口径未生效）")

    if not ors:
        print("FAIL 无 OR 条目")
        return 1

    for o in ors:
        oid = o.get("orId", "?")
        for k in NINE:
            v = o.get(k)
            if not v:
                issues.append(f"{oid}: 缺九项字段 {k}")
        if not o.get("ft"):
            issues.append(f"{oid}: 无 FT 行为锚（§14.0）")
        cases = o.get("acceptanceCases") or []
        for c in cases:
            if not MECH.search(c):
                issues.append(f"{oid}: 验收用例不可机械执行: {c[:60]}")

    # 追溯链：OR 编号必须在任一分解表出现（SAG 表或 COG 表）
    texts = []
    for p in (DECOMP, DECOMP_COG):
        if p.is_file():
            texts.append(p.read_text(encoding="utf-8"))
    joined = "\n".join(texts)
    if joined:
        for o in ors:
            oid = o.get("orId")
            if oid and oid not in joined:
                issues.append(f"{oid}: 在 TR2 分解表中无对应条目（追溯链断裂）")

    if issues:
        print("FAIL tr1-or:")
        for i in issues:
            print("  ", i)
        return 1

    print(f"PASS tr1-or ors={len(ors)} nine_fields=9 ft_anchors={sum(len(o.get('ft', [])) for o in ors)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
