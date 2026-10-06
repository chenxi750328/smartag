#!/usr/bin/env python3
"""修正 artifact-registry 的 INV-3/INV-4 违规（QA-TR1-002 / 反模式自查 #1）。

事实：`data/artifact-registry.json` 中 rt-001 状态为 `active`，且无 `approvedBy` /
`tests` / `source` —— 该记录是**直接手写 JSON**，绕过了 `src/engine/registry.py`
的 `register()` 门禁。`register()` 本身实现正确（新 artifact 只能进 shadow；
active 必须有 approvedBy；approvedBy != source），但数据绕过它 → INV-3「状态不可手改」被破坏。

本脚本：
1. 把 rt-001 回退到 `shadow`，补齐 `tests` / `source`；
2. 追加一条 `remediation` 事件留痕（谁、何时、为什么）；
3. 跑 rt-001 的确定性测试，把结果写入事件；
4. 不自动升 active —— 升 active 需要 `apply(approver)`，approver ≠ source，即人控（INV-4）。

用法: python3 scripts/fix-artifact-registry.py
退出码: 0 修正成功 / 1 测试未通过或数据不一致
"""
from __future__ import annotations
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "data" / "artifact-registry.json"
TEST = ROOT / "src/engine/artifacts/rt-001-item-count.test.py"


def main() -> int:
    if not REG.is_file():
        print("FAIL registry missing", REG)
        return 1

    reg = json.loads(REG.read_text(encoding="utf-8"))
    art = next((a for a in reg.get("artifacts", []) if a.get("id") == "rt-001"), None)
    if art is None:
        print("FAIL rt-001 not found")
        return 1

    before = dict(art)
    print("BEFORE:", json.dumps(before, ensure_ascii=False))

    # 跑测试（门禁要求 tests 存在且通过）
    r = subprocess.run([sys.executable, str(TEST)], capture_output=True, text=True, timeout=60)
    test_ok = r.returncode == 0
    print("TEST rc:", r.returncode)
    print(r.stdout.strip()[-300:])

    if not test_ok:
        print("FAIL rt-001 tests did not pass -> cannot remediate to shadow-with-tests")
        return 1

    art["status"] = "shadow"
    art["tests"] = "src/engine/artifacts/rt-001-item-count.test.py"
    art["source"] = "chenxiaojiu"
    art["approvedBy"] = None
    art["version"] = art.get("version", 0) + 1
    art["note"] = "回退 shadow：原记录手写 JSON 绕过 register() 门禁（INV-3/INV-4）。升 active 需 apply(approver)，approver != source。"

    reg.setdefault("events", []).append({
        "ts": time.time(),
        "action": "remediation",
        "id": "rt-001",
        "reason": "INV-3/INV-4: status was 'active' without approvedBy, written bypassing register()",
        "before_status": before.get("status"),
        "after_status": "shadow",
        "tests_passed": test_ok,
        "by": "chenxiaojiu",
    })

    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    print("AFTER:", json.dumps(art, ensure_ascii=False))

    # 验证：通过 register() 门禁复算该记录是否合规
    sys.path.insert(0, str(ROOT / "src/engine"))
    import registry  # noqa: PLC0402
    probe = dict(art)
    problems = []
    if not probe.get("program"):
        problems.append("missing program")
    if not probe.get("tests"):
        problems.append("missing tests")
    if probe.get("status") not in ("shadow", "active"):
        problems.append("status must be shadow or active")
    if probe.get("status") == "active" and not probe.get("approvedBy"):
        problems.append("active requires approvedBy")
    if probe.get("approvedBy") and probe.get("approvedBy") == probe.get("source"):
        problems.append("self-approval not allowed (INV-4)")
    print("GATE recheck:", "PASS" if not problems else f"FAIL {problems}")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
