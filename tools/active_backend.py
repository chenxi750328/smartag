#!/usr/bin/env python3
"""active_backend — 默认模型/上游的唯一真源：config/local-backend.json 的 active 后端。

背景（2026-12-23 陈正秋）：27B 已退役（总裁裁决 TSK-DEC-0922=A，2026-12-17），
但若干脚本仍把 qwen3.8:27b-* 写死为默认模型。本模块提供：
  - active_model()         当前默认模型名（active 后端的 dsl_model）
  - active_upstream_key()  active 后端的 proxy_upstream_key（供路由兜底）
读取失败一律回落 35B（35B 长期独占 4090，总裁 2026-12-17 裁定），绝不回落到 27B。

自证：python3 tools/_test-active-backend.py（如有）；或直接 python3 tools/active_backend.py 打印结果。
"""
from __future__ import annotations
import json
import os

LB_PATH = os.environ.get("LOCAL_BACKEND_JSON", "/home/cx/dptest/config/local-backend.json")
FALLBACK_MODEL = "qwen4-35b-a3b-128k"   # active 读不到时的回落：35B 现役模型
FALLBACK_UPSTREAM_KEY = "qwen4"          # 路由兜底：qwen4 上游（8123）


def _load():
    with open(LB_PATH, encoding="utf-8") as f:
        return json.load(f)


def active_model() -> str:
    """当前默认模型名。跟随 local-backend.json 的 active；读失败回落 35B。"""
    try:
        lb = _load()
        bk = (lb.get("backends") or {}).get(lb.get("active")) or {}
        m = (bk.get("dsl_model") or "").strip()
        if m:
            return m
    except Exception:
        pass
    return FALLBACK_MODEL


def active_upstream_key() -> str:
    """active 后端的 proxy_upstream_key；读失败回落 qwen4。"""
    try:
        lb = _load()
        bk = (lb.get("backends") or {}).get(lb.get("active")) or {}
        k = (bk.get("proxy_upstream_key") or "").strip()
        if k:
            return k
    except Exception:
        pass
    return FALLBACK_UPSTREAM_KEY


if __name__ == "__main__":
    print(f"active_model={active_model()} active_upstream_key***")