#!/usr/bin/env python3
"""runtime-invoke-v1 schema 结构校验（不依赖第三方库）。

检查：
1. 合法 JSON Schema 结构（$schema / type / required / properties / additionalProperties 显式）
2. canonical 冻结字段齐套：agentId / prompt / attemptNumber / maxAttempts / mode / timeoutMs / taskName
3. traceId 由编排层生成（适配器不得推断）—— 文档层面声明
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "submission" / "runtime-invoke-v1.schema.json"

CANONICAL = ["agentId", "prompt", "attemptNumber", "maxAttempts", "mode", "timeoutMs", "taskName"]


def main() -> int:
    if not SCHEMA.is_file():
        print("FAIL missing runtime-invoke-v1.schema.json")
        return 1

    try:
        s = json.loads(SCHEMA.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"FAIL schema not valid JSON: {e}")
        return 1

    issues = []
    if not s.get("$schema"):
        issues.append("缺 $schema 声明")
    if s.get("type") != "object":
        issues.append("根 type 必须为 object")
    if not isinstance(s.get("required"), list):
        issues.append("required 必须是数组")
    if not isinstance(s.get("properties"), dict):
        issues.append("properties 必须是对象")
    if "additionalProperties" not in s:
        issues.append("additionalProperties 必须显式声明")

    props = s.get("properties") or {}
    for f in CANONICAL:
        if f not in props:
            issues.append(f"缺 canonical 冻结字段: {f}")

    if issues:
        print("FAIL runtime-schema:")
        for i in issues:
            print("  ", i)
        return 1

    print(f"PASS runtime-schema required={len(s.get('required', []))} props={len(props)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
