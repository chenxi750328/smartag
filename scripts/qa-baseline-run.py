#!/usr/bin/env python3
"""SmartAG QA 门禁基线（本地版）。

跑 SmartAG 自己的材料，不借用 vcompany 门禁 —— vcompany 门禁 ROOT 硬编码，
对 SmartAG 材料无效（QA-TR1-001）。

tier: ci | tr1
  - 两种 tier 当前同跑全部 15 门（本基线未定义逐门 tier 归属，不做子集裁剪）；
  - tier 是报告口径，不改变门禁集合与判据。
  - 非法 tier 一律 fail-closed（exit 2）：门禁不得静默吞掉无效输入、
    更不得静默回退成 ci 照常放行（2026-10-28 判据缺陷修复，WO-AUDIT-13）。

维护归属：QA 席（测试席）主笔。
  2026-10-28 WO-AUDIT-13 门禁判据移交：VP 退出主笔，测试席（陈正齐）
  书面接收并对判据正确性负责；此后判据改动须由测试席署名。
  改动记录：2026-10-28 陈正齐（tier 解析 fail-closed + 单门超时 + 本注释）。

用法：
  python3 scripts/qa-baseline-run.py                 # 默认 tier=ci
  python3 scripts/qa-baseline-run.py --tier ci
  python3 scripts/qa-baseline-run.py --tier tr1
  python3 scripts/qa-baseline-run.py ci              # 裸参兼容形式

单门超时：默认 300s，可用 QA_GATE_TIMEOUT_SEC 覆盖；超时判该门 FAIL（门禁不得挂死）。
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALID_TIERS = ("ci", "tr1")
DEFAULT_GATE_TIMEOUT_SEC = 300

GATES = [
    ("TR1-OR", "scripts/spec-verify-tr1-or.py"),
    ("DELIVERY-SCOPE", "scripts/qa-delivery-scope-check.py"),
    ("RUNTIME-SCHEMA", "scripts/verify-runtime-schema.py"),
    ("ARCH-DOC-COG", "scripts/qa-arch-doc-cog.py"),
    ("ARCH-DOC-SAG", "scripts/qa-arch-doc-sag.py"),
    ("BOM", "scripts/qa-bom-check.py"),
    ("MINUTES", "scripts/dual-ag-minutes-check.py"),
    ("TESTS", None),  # None 表示用 unittest 直接跑
    ("CLOSURE", "scripts/closure-stats.py"),
    ("QA-SIGNATURE", "scripts/qa-signature-check.py"),
    ("CHECKLIST", "scripts/checklist-gate.py"),
    ("RELIABILITY", "scripts/qa-reliability-check.py"),
    ("TR2-DECOMP", "scripts/qa-tr2-decomp-check.py"),
    ("REQ-ANALYSIS", "scripts/qa-req-analysis-check.py"),
    ("COST-OPTION", "scripts/qa-cost-option-check.py"),
]


def parse_tier(argv):
    """解析 tier。接受 --tier ci|tr1、--tier=ci|tr1、裸 ci|tr1；无参默认 ci。

    非法/缺值的 tier 抛 ValueError（调用方 fail-closed exit 2）。
    """
    tier = None
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--tier":
            if i + 1 >= len(argv):
                raise ValueError("--tier 需要取值（ci|tr1）")
            tier = argv[i + 1]
            i += 2
            continue
        if a.startswith("--tier="):
            tier = a.split("=", 1)[1]
            i += 1
            continue
        if a in VALID_TIERS:
            tier = a
            i += 1
            continue
        raise ValueError(f"无法识别的参数: {a!r}（期望 --tier ci|tr1 或裸 ci|tr1）")
    if tier is None:
        return "ci"
    if tier not in VALID_TIERS:
        raise ValueError(f"非法 tier: {tier!r}（允许值: {' | '.join(VALID_TIERS)}）")
    return tier


def gate_timeout_sec() -> int:
    raw = os.environ.get("QA_GATE_TIMEOUT_SEC", "")
    try:
        v = int(raw)
    except ValueError:
        return DEFAULT_GATE_TIMEOUT_SEC
    return v if v > 0 else DEFAULT_GATE_TIMEOUT_SEC


def run(label, script):
    timeout = gate_timeout_sec()
    if script is None:
        r = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=timeout,
        )
        tail = (r.stdout + r.stderr).strip()
        return label, r.returncode == 0, tail.splitlines()[-1] if tail else f"exit={r.returncode}"
    sp = ROOT / script
    if not sp.exists():
        return label, False, f"missing gate {script}"
    try:
        r = subprocess.run([sys.executable, str(sp)], cwd=str(ROOT),
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return label, False, f"gate timeout after {timeout}s（QA_GATE_TIMEOUT_SEC 可覆盖）"
    out = (r.stdout + r.stderr).strip()
    return label, r.returncode == 0, out.splitlines()[-1] if out else f"exit={r.returncode}"


def main() -> int:
    try:
        tier = parse_tier(sys.argv)
    except ValueError as e:
        print(f"FAIL-BASELINE: {e}（门禁判据 fail-closed：非法 tier 不得静默回退 ci）")
        return 2
    results = [run(l, s) for l, s in GATES]
    failed = 0
    for label, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'} {label}: {detail}")
        if not ok:
            failed += 1
    print(f"tier={tier} gates={len(results)} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
