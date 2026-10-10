#!/usr/bin/env python3
"""COG 侧架构文档门禁（G-ARCH-L1 的 COG 对应物）。

为什么需要：vcompany 的 qa-arch-doc-l1.py 里
    ROOT = Path(__file__).resolve().parents[1]
硬编码指向 vcompany monorepo，读的是
    vcompany/docs/03-ipd/TR1-领域架构与运行时_V1.md
它**不读 COG/SmartAG 材料** —— 这就是 QA-TR1-001 的根因：
vcompany 门禁 PASS 不能证明 COG 架构文档齐套。

本件把同一关键词表指向 COG 的 HLD，使「裁剪手跑」有可复算的真源。
关键词表逐条抄自 /home/cx/vcompany/scripts/qa-arch-doc-l1.py（只读，未改 vcompany）。

用法: python3 scripts/qa-arch-doc-cog.py [hld_path]
退出码: 0 PASS / 1 FAIL
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# 复算根因（批注 #37）：本件只扫 HLD，被批注点名的 03-领域架构.md 从未被扫过 ⇒ 形体问题免检。
# 落格：默认扫两件，任一 FAIL 则整体 FAIL。
DEFAULT_HLD = Path("/home/cx/dptest/docs/cog/HLD-L1-L3.md")
DEFAULT_EXTRA = Path("/home/cx/dptest/docs/ipd/TR1/03-领域架构.md")

# 与 vcompany qa-arch-doc-l1.py REQUIRED 逐条一致
REQUIRED = [
    ("L1", "L1 域"),
    ("L2", "L2 编排"),
    ("L3", "L3 运行时 Adapter"),
    ("Adapter", "IRuntimeAdapter"),
    ("invoke", "invokeAsync"),
    ("逻辑", "逻辑"),
    ("开发", "runtime-invoke"),
]

# 检查单额外要求（vcompany-ref/03-ipd/TR1-检查单_草案.md 必过项）
EXTRA = [
    ("数据流", "数据流"),
    ("动态执行", "动态执行"),
    ("静态契约", "静态契约"),
    ("状态带", "状态带"),
]

# 分层覆盖（L1..L4 必须各自出现为标题）
LAYERS = ["L1", "L2", "L3", "L4"]


def check(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    bad = []
    missing_kw = [label for label, needle in REQUIRED + EXTRA if needle not in text]
    if missing_kw:
        bad.append(f"{path.name} 缺关键词: {', '.join(missing_kw)}")
    missing_layer = [layer for layer in LAYERS
                     if f"## {layer} ·" not in text and f"### {layer} " not in text
                     and f"{layer} 层" not in text and f"{layer} ·" not in text]
    if missing_layer:
        bad.append(f"{path.name} 缺层级标题: {', '.join(missing_layer)}")
    return bad


def main() -> int:
    paths = [Path(p) for p in sys.argv[1:]] or [DEFAULT_HLD, DEFAULT_EXTRA]
    bad = []
    for p in paths:
        if not p.is_file():
            bad.append(f"真源缺失: {p}")
            continue
        bad += check(p)
    if bad:
        print("FAIL cog-arch-doc:", "; ".join(bad))
        return 1
    print(f"PASS cog-arch-doc: files={len(paths)} keywords={len(REQUIRED) + len(EXTRA)} "
          f"layers={len(LAYERS)} scanned={', '.join(str(p) for p in paths)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
