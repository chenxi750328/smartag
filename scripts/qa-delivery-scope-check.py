#!/usr/bin/env python3
"""SmartAG 交付范围门禁（本地版）。

规则对齐 vcompany/scripts/qa-delivery-scope-check.py，但 ROOT 指向 SmartAG 仓。
vcompany 门禁硬编码 ROOT=vcompany，不覆盖 SmartAG 材料 —— 这是 QA-TR1-001 的根因。
本脚本让 SmartAG 的 TR1 材料可被机读门禁真实校验。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "submission" / "delivery-scope.json"


def main() -> int:
    if not SCOPE.is_file():
        print("FAIL missing submission/delivery-scope.json")
        return 1

    data = json.loads(SCOPE.read_text(encoding="utf-8"))
    issues: list[str] = []
    delivered = 0
    undelivered = 0

    for item in data.get("items", []):
        st = item.get("status")
        iid = item.get("id", "?")
        arts = item.get("artifacts") or []
        if st == "delivered":
            delivered += 1
            if not arts:
                issues.append(f"{iid}: delivered 必须列 artifacts（可验证路径）")
            for rel in arts:
                p = ROOT / rel
                if rel.endswith("/"):
                    if not p.is_dir():
                        issues.append(f"{iid}: delivered missing dir: {rel}")
                elif not p.is_file():
                    issues.append(f"{iid}: delivered missing file: {rel}")
        elif st in ("undelivered", "held"):
            undelivered += 1
            if not item.get("plannedIn") and not item.get("heldUntil"):
                issues.append(f"{iid}: undelivered/held 必须有 plannedIn 或 heldUntil")
            for rel in arts:
                if (ROOT / rel).is_file():
                    issues.append(
                        f"INCONSISTENCY: {rel} 存在但 scope 标 {st} —— 改 delivered 或删文件"
                    )
        else:
            issues.append(f"{iid}: unknown status {st}")

    if issues:
        print("FAIL delivery-scope:")
        for i in issues:
            print("  ", i)
        return 1

    print(f"PASS delivery-scope delivered={delivered} undelivered_or_held={undelivered}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
