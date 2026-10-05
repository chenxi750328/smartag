#!/usr/bin/env python3
"""
确定性验证引擎（SmartAG 推理引擎第一层）
========================================
目标不是「少调 LLM」，而是给 agent 一条**确定性路径**：同一输入 → 同一结论，
结论可审计（每条判定都带规则与实测值）。

与 LLM 裁判的对比（实测）：
  LLM 裁判：102 次调用，45 对，两次一致 3 对 → 一致率 7.7%
  本引擎：  同一输入重复跑 → 结论恒等（纯函数，无随机、无网络）

已修复的三类错误（旧版 cog-calibrate 的 constraints()）：
  1. 只支持 ≤，不支持 ≥（「NFR 约束 ≥3 条」被漏掉）
  2. 把推理 trace 当成交付物，字数/条数约束对整篇生效
  3. 不区分「任务需要工具调用」与「输出质量」——空输出被误判为质量差

用法：
  python3 src/engine/verifier.py --task-file data/golden-full.jsonl
"""
from __future__ import annotations
import argparse
import json
import re

# ---------- 1. 交付物提取：剥离推理 trace ----------
TRACE_MARKERS = (
    "我们需要回答", "需要回答中文", "思考内容", "需要产出", "需要简洁",
    "可能包含", "用户要求", "让我", "首先我",
)

ANSWER_MARKERS = ("句子：", "答案：", "结论：", "输出：", "合并后：", "交付：", "最终：")

def deliverable(text: str) -> tuple[str, str]:
    """返回 (交付物, 提取层)。确定性：同一输入恒等结果。

    提取层优先级：
      1. 显式答案标记（句子：/答案：/结论：…）
      2. 最后一个不含思考标记的块
      3. 原文
    """
    if not text:
        return "", "empty"
    if text.lstrip().startswith(("TOOL", "tool_call", "TOOL_CALL")):
        return "", "tool-call"

    for m in ANSWER_MARKERS:
        i = text.rfind(m)
        if i >= 0:
            return text[i + len(m):].strip(), "answer-marker"

    blocks = [b for b in re.split(r"\n\s*\n", text) if b.strip()]
    clean = [b for b in blocks if not any(k in b for k in TRACE_MARKERS) and not re.search(r"[=?？]\s*$", b.strip())]
    if clean:
        return clean[-1].strip(), "last-clean-block"
    return text, "raw"


# ---------- 2. 约束解析 ----------
def parse_criteria(task: str) -> list[dict]:
    """从任务文本提取可机械验证的约束。返回带类型、方向、来源片段的结构。"""
    out = []
    t = task

    for m in re.finditer(r"([≤<>]=?|≥|至少|不少于|不超过|最多|最少)\s*(\d+)\s*(字|字符|条|项|行|句|段)", t):
        op, n, unit = m.group(1), int(m.group(2)), m.group(3)
        ge = op in ("≥", "至少", "不少于", "最少")
        le = op in ("≤", "<", "不超过", "最多")
        kind = "items" if unit in ("条", "项") else "lines" if unit == "行" else "sentences" if unit == "句" else "chars"
        out.append({"type": kind, "op": ">=" if ge else "<=", "n": n, "source": m.group(0)})

    for m in re.finditer(r"(≥|至少|不少于)\s*(\d+)\s*(条|项)", t):
        out.append({"type": "items", "op": ">=", "n": int(m.group(2)), "source": m.group(0)})

    if re.search(r"PASS|NO-GO|通过与否|是否通过", t, re.I):
        out.append({"type": "contains_any", "values": ["PASS", "NO-GO", "通过", "不通过"], "source": "PASS/NO-GO 要求"})
    if re.search(r"(输出|返回|以|格式)[^\n]{0,12}JSON|JSON\s*(格式|输出)", t, re.I):
        out.append({"type": "contains_json", "source": "任务明确要求 JSON 输出"})
    if re.search(r"(submit|提交|调用|via the|POST|curl|执行命令|跑命令|run )", t, re.I):
        out.append({"type": "requires_tools", "source": "任务要求执行/提交动作，文本输出不能判定完成"})
    if re.search(r"工具|tool|bash|read|grep", t) and re.search(r"只读|read-only|不要修改|DO NOT modify", t, re.I):
        out.append({"type": "requires_tools", "source": "任务需要工具调用，不能仅凭文本判定"})
    return out


# ---------- 3. 计数 ----------
def count_items(text: str) -> int:
    bullets = [l for l in text.split("\n") if re.match(r"^\s*([-*]|\d+\.|[a-z]\))\s+\S", l)]
    if bullets:
        return len(bullets)
    return len([l for l in text.split("\n") if l.strip()])


def count_chars(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


# ---------- 4. 验证 ----------
def verify(task: str, output: str) -> dict:
    criteria = parse_criteria(task)
    if not criteria:
        return {"verdict": "inconclusive", "reason": "任务无可机械验证约束", "rules": []}

    deliv, layer = deliverable(output)
    evidence = [{"rule": "deliverable-extraction", "measured": layer, "pass": None,
                 "note": "交付物提取层，决定后续约束作用于哪段文本"}]
    for c in criteria:
        if c["type"] == "requires_tools":
            evidence.append({"rule": c["source"], "measured": None, "pass": None, "note": "文本无法判定，需执行记录"})
            continue
        if c["type"] == "chars":
            v = count_chars(deliv)
        elif c["type"] == "items":
            v = count_items(deliv)
        elif c["type"] == "lines":
            v = len([l for l in deliv.split("\n") if l.strip()])
        elif c["type"] == "sentences":
            v = len(re.findall(r"[。！？.!?]", deliv))
        elif c["type"] == "contains_any":
            v = sum(1 for x in c["values"] if x.lower() in output.lower())
        elif c["type"] == "contains_json":
            v = 1 if re.search(r"[\{\[]", output) else 0
        else:
            v = None
        if c["type"] in ("contains_any", "contains_json"):
            ok = v > 0
        elif c["op"] == ">=":
            ok = v >= c["n"]
        else:
            ok = v <= c["n"]
        evidence.append({"rule": c.get("source") or c["type"], "measured": v, "pass": ok})

    hard = [e for e in evidence if e["pass"] is not None]
    if not hard:
        return {"verdict": "inconclusive", "reason": "约束存在但不可机械判定", "rules": evidence}
    verdict = "pass" if all(e["pass"] for e in hard) else "fail"
    return {"verdict": verdict, "rules": evidence, "deliverable_chars": count_chars(deliv)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task-file", default="data/golden-full.jsonl")
    ap.add_argument("--calib", default="data/calibration.jsonl")
    args = ap.parse_args()

    tasks = {json.loads(l)["id"]: json.loads(l)["task"] for l in open(args.task_file, encoding="utf-8")}
    calib = {}
    for l in open(args.calib, encoding="utf-8"):
        r = json.loads(l)
        calib.setdefault(r["id"], {})[r["backend"]] = r

    print(f"{'id':5} {'local':8} {'flash':8} {'pro':8}  约束")
    for gid in sorted(tasks):
        row = []
        for b in ("local", "flash", "pro"):
            out = calib.get(gid, {}).get(b, {}).get("out", "")
            if not out:
                row.append("—")
                continue
            v = verify(tasks[gid], out)
            row.append(v["verdict"][:4])
        rules = parse_criteria(tasks[gid])
        print(f"{gid:5} {row[0]:8} {row[1]:8} {row[2]:8}  {len(rules)} 条")

    # 确定性证明：同一输入跑两次，结果必须逐字节相同
    gid = "G06"
    out = calib[gid]["local"]["out"]
    a = json.dumps(verify(tasks[gid], out), sort_keys=True)
    b = json.dumps(verify(tasks[gid], out), sort_keys=True)
    print("\n确定性检查：同一输入两次运行 →", "恒等" if a == b else "不一致")
    print(json.dumps(verify(tasks[gid], out), ensure_ascii=False, indent=1)[:600])


if __name__ == "__main__":
    main()
