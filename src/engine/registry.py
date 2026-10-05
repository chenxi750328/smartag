#!/usr/bin/env python3
"""
Artifact 注册与执行（代码控制，不是沙箱）
========================================
原则：未经验证的 artifact 永远不加载；验证者不能是生成者。

执行方式：子进程 + 超时 + 只读输入。这是工程控制，不是安全沙箱。
总裁判断：沙箱是工程问题，不影响当前项目，先相信自己的代码。

用法：
  python3 src/engine/registry.py --list
  python3 src/engine/registry.py --run rt-001 --input '{"text":"..."}'
"""
from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REGISTRY = os.path.join(ROOT, "data", "artifact-registry.json")
ART_DIR = os.path.join(ROOT, "src", "engine", "artifacts")
TIMEOUT_S = 10


def load():
    if os.path.exists(REGISTRY):
        return json.load(open(REGISTRY, encoding="utf-8"))
    return {"artifacts": [], "events": []}


def save(reg):
    os.makedirs(os.path.dirname(REGISTRY), exist_ok=True)
    json.dump(reg, open(REGISTRY, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def register(reg, artifact: dict) -> dict:
    """注册门禁：
      1. 必须有 program 路径
      2. 必须有 tests 且 status == verified
      3. verified_by != source（不能自证）
    """
    problems = []
    if not artifact.get("program"):
        problems.append("missing program")
    if not artifact.get("tests"):
        problems.append("missing tests")
    if artifact.get("status") != "verified":
        problems.append("status must be verified")
    if artifact.get("source") == artifact.get("verified_by"):
        problems.append("self-verification not allowed")
    if problems:
        reg["events"].append({"ts": time.time(), "action": "register_rejected",
                              "id": artifact.get("id"), "reason": problems})
        save(reg)
        return {"ok": False, "reason": problems}
    reg["artifacts"].append(artifact)
    reg["events"].append({"ts": time.time(), "action": "register", "id": artifact["id"]})
    save(reg)
    return {"ok": True, "id": artifact["id"]}


def run(reg, artifact_id: str, payload: dict) -> dict:
    art = next((a for a in reg["artifacts"] if a["id"] == artifact_id), None)
    if not art:
        return {"ok": False, "reason": "artifact not found"}
    if art.get("status") != "verified":
        return {"ok": False, "reason": "artifact not verified; refusing to load"}
    path = art["program"]
    if not os.path.exists(path):
        return {"ok": False, "reason": "program file missing"}
    try:
        p = subprocess.run([sys.executable, path, json.dumps(payload)],
                           capture_output=True, text=True, timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        art["fail_count"] = art.get("fail_count", 0) + 1
        reg["events"].append({"ts": time.time(), "action": "run_timeout", "id": artifact_id})
        save(reg)
        return {"ok": False, "reason": "timeout"}
    ok = p.returncode == 0
    art["hit_count"] = art.get("hit_count", 0) + 1
    if not ok:
        art["fail_count"] = art.get("fail_count", 0) + 1
    reg["events"].append({"ts": time.time(), "action": "run", "id": artifact_id,
                          "exit": p.returncode, "ok": ok})
    save(reg)
    return {"ok": ok, "stdout": p.stdout, "stderr": p.stderr, "exit": p.returncode}


def main():
    reg = load()
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--run")
    ap.add_argument("--input", default="{}")
    a = ap.parse_args()
    if a.list:
        for art in reg["artifacts"]:
            print(f"{art['id']:10} {art['status']:9} hits={art.get('hit_count',0)} fails={art.get('fail_count',0)} pattern={art['pattern']}")
        print(f"事件 {len(reg['events'])} 条")
    elif a.run:
        print(json.dumps(run(reg, a.run, json.loads(a.input)), ensure_ascii=False, indent=1))
    else:
        print(json.dumps(reg, ensure_ascii=False, indent=1)[:1200])


if __name__ == "__main__":
    main()
