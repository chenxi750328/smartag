#!/usr/bin/env python3
# ROLE: report/oneoff（无 rc 契约、非库）
"""tools/memory-extract.py — 把存量知识灌进 mem0（结构化零成本 / 自由文本用 27B 低频抽）

源：
  claims    reports/claims.jsonl            结构化，零 LLM
  tasks     data/task-registry.jsonl        结构化，只取 done/closed
  lessons   data/*/memory/lessons.jsonl     结构化，零 LLM
  rulings   reports/president-pending-queue.jsonl  结构化（裁了什么）
  docs      docs/**/*.md                    设计/分析文档分段
  reports   reports/**/*.md                 分析报告分段（2026-11-13 补）
  recent    data/*/memory/recent.md         席位记忆真源
  president 会话里的总裁消息（决策语气）    ← 用 QW27B 抽，低频、单并发、可断点续跑

纪律（AGENTS.md）：27B 并发 ≤2，先 acquire 槽位；本脚本单线程 + sleep，占用极小。
断点：reports/memory-extract-state.json（每源一个游标 + 已写 hash 集合）
去重：写入前 mem0 /search 相似度 ≥0.93 跳过；同 hash 跳过。
用法：
  python3 tools/memory-extract.py --source claims --dry-run
  python3 tools/memory-extract.py --source president --limit 5
  python3 tools/memory-extract.py --source all --limit 20
"""
import argparse, glob, hashlib, json, os, re, subprocess, sys, time
import urllib.request

BASE = "/home/cx/dptest"
API = os.environ.get("MEM_EXTRACT_API", "http://127.0.0.1:8766")
STATE = os.environ.get("MEM_EXTRACT_STATE", f"{BASE}/reports/memory-extract-state.json")
LLM = os.environ.get("MEM_EXTRACT_LLM", "http://127.0.0.1:8310/v1/chat/completions")
# 2026-12-23 陈正秋：原默认 qwen3.8:27b-16k（27B 已退役）。默认跟随 local-backend.json 的 active 后端，
# 仍可用环境变量 MEM_EXTRACT_MODEL 覆盖。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from active_backend import active_model
MODEL = os.environ.get("MEM_EXTRACT_MODEL") or active_model()
# TSK-DEL-1128：默认路径由 DSH_HOME 推导（缺省 ~/.dsh-02），不再硬编码绝对路径
DSH_HOME = os.environ.get("DSH_HOME") or os.path.expanduser("~/.dsh-02")
SESSION_GLOB = os.environ.get(
    "MEM_EXTRACT_SESSION_GLOB",
    os.path.join(DSH_HOME, "sessions", "*", "*", "session.v4.jsonl.zstd"),
)
MAX_TOKENS = int(os.environ.get("MEM_EXTRACT_MAX_TOKENS", "2000"))
QUARANTINE_AFTER = int(os.environ.get("MEM_EXTRACT_QUARANTINE_AFTER", "4"))
AG_CHAT_MARK = re.compile(r"(【发件人|【回执|基于：|【未声明来意】|【派单|【回执合并|【技术输入|【请示|【告警|chat-20\d{6}|【陈[^】]{1,24}(→|·))")
DEDUP_SCORE = 0.93
CALLER = os.environ.get("MEM_EXTRACT_CALLER", "chenxiaojiu")

def load_state():
    try: return json.load(open(STATE, encoding="utf-8"))
    except Exception: return {"cursors": {}, "hashes": []}

def save_state(st):
    st["hashes"] = st.get("hashes", [])[-20000:]
    st["recent_hashes"] = st.get("recent_hashes", [])[-40000:]
    st["docs_hashes"] = st.get("docs_hashes", [])[-60000:]
    st["reports_hashes"] = st.get("reports_hashes", [])[-60000:]
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def post(path, payload, timeout=60):
    req = urllib.request.Request(
        API + path,
        data=json.dumps(payload).encode(),
        headers={"content-type": "application/json", "x-ag-id": CALLER},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())

def h(text): return hashlib.sha256(text.strip().encode()).hexdigest()[:16]

def already(text, st):
    return h(text) in set(st.get("hashes", []))

def near_dup(text):
    try:
        r = post("/search", {"query": text, "user_id": "vcompany", "limit": 1}, timeout=20)
        res = r.get("results") or []
        return bool(res) and float(res[0].get("score") or 0) >= DEDUP_SCORE
    except Exception:
        return False

def write_fact(text, tags, pinned=False, st=None, dry=False, near=True,
               hset="hashes", scope=None, user_id=None, metadata=None):
    """写一条事实。scope=None → 共享库（vcompany，需审批）；
    scope='seat' + user_id=<ag> → 该席位的座位记忆（seat:<ag>，免审批，AG 自己 scope=all 能检索到）。
    hset 指定用哪套去重集合（recent 源用自己的，避免与其它源混）。
    metadata 透传 provenance（source/path），infra-health 用这两字段算可溯源率。
    """
    text = text.strip()
    if len(text) < 8: return "skip-short"
    if st and h(text) in set(st.get(hset, [])):
        return "skip-hash"
    if near and near_dup(text): return "skip-near"
    if dry: return "would-add"
    payload = {
        "text": text,
        "user_id": user_id or "vcompany",
        "tags": tags,
        "pinned": pinned,
    }
    if scope:
        payload["scope"] = scope
    if metadata:
        payload["metadata"] = {k: v for k, v in metadata.items() if v is not None}
    post("/add", payload, timeout=60)
    if st is not None:
        st.setdefault(hset, []).append(h(text))
    return "added"

# ---------- 结构化源 ----------
def src_claims(st, limit, dry):
    n = 0
    for line in open(f"{BASE}/reports/claims.jsonl", encoding="utf-8"):
        line = line.strip()
        if not line: continue
        try: c = json.loads(line)
        except Exception: continue
        text = c.get("claim") or c.get("statement") or c.get("text")
        if not text: continue
        tags = [c.get("kind") or c.get("type") or "claim"]
        r = write_fact(text, tags, st=st, dry=dry, near=False)
        print(f"  [{r}] {text[:60]}")
        n += 1
        if limit and n >= limit: break
    return n

def src_tasks(st, limit, dry):
    n = 0
    for line in open(f"{BASE}/data/task-registry.jsonl", encoding="utf-8"):
        try: t = json.loads(line)
        except Exception: continue
        if not t.get("id") or not t.get("title"): continue
        text = f"{t.get('id')}｜{t.get('title')}｜状态 {t.get('status')}｜负责人 {(t.get('owner_seat') or t.get('owner') or '—')}"
        r = write_fact(text, ["task", t.get("category") or "DEL"], st=st, dry=dry, near=False)
        print(f"  [{r}] {text[:60]}")
        n += 1
        if limit and n >= limit: break
    return n

def src_lessons(st, limit, dry):
    n = 0
    for f in glob.glob(f"{BASE}/data/*/memory/lessons.jsonl"):
        ag = f.split("/data/")[1].split("/")[0]
        for line in open(f, encoding="utf-8"):
            try: l = json.loads(line)
            except Exception: continue
            if not isinstance(l, dict):
                continue
            text = l.get("lesson") or l.get("text")
            if not text: continue
            r = write_fact(f"教训（{ag}）：{text}", ["lesson", ag], st=st, dry=dry, near=False)
            print(f"  [{r}] {text[:60]}")
            n += 1
            if limit and n >= limit: return n
    return n

def src_rulings(st, limit, dry):
    n = 0
    for line in open(f"{BASE}/reports/president-pending-queue.jsonl", encoding="utf-8"):
        try: r0 = json.loads(line)
        except Exception: continue
        title = r0.get("title") or r0.get("doc")
        if not title: continue
        text = f"待裁事项（{r0.get('category')}）：{title}"
        r = write_fact(text, ["ruling", r0.get("category") or "misc"], st=st, dry=dry, near=False)
        print(f"  [{r}] {text[:60]}")
        n += 1
        if limit and n >= limit: break
    return n

def src_recent(st, limit, dry):
    """recent.md（席位记忆真源）→ mem0：每个 ## 段一条事实，hash 去重、增量补齐。

    2026-11-12 总裁纠正：mem0 抽取源漏了 recent.md，导致席位工作记忆永远进不了
    mem0 检索池。本函数补上第 6 个源。段正文截 400 字控制体积；<!--注释--> 跳过。
    """
    n = 0
    for p in sorted(glob.glob(f"{BASE}/data/*/memory/recent.md")):
        ag = p.split("/data/")[1].split("/")[0]
        try:
            lines = open(p, encoding="utf-8", errors="replace").read().split("\n")
        except Exception:
            continue
        i = 0
        while i < len(lines):
            if not lines[i].startswith("## "):
                i += 1
                continue
            title = lines[i][3:].strip()
            j = i + 1
            body_lines = []
            while j < len(lines) and not lines[j].startswith("## "):
                if not lines[j].strip().startswith("<!--"):
                    body_lines.append(lines[j])
                j += 1
            body = "\n".join(body_lines).strip()
            clean = body.replace("（暂无）", "").replace("（无）", "").strip(" -—\n")
            if len(clean) < 4:
                i = j
                continue
            fact = f"【recent·{ag}】{title}"
            if body:
                fact += " — " + clean[:400]
            if len(fact) > len(f"【recent·{ag}】") + 2:
                r = write_fact(
                    fact, ["recent", ag],
                    st=st, dry=dry, near=False,
                    hset="recent_hashes", scope="seat", user_id=ag,
                    metadata={"source": "recent", "path": f"data/{ag}/memory/recent.md"},
                )
                if r in ("added", "would-add"):
                    print(f"  [{r}] {fact[:70]}")
                    n += 1
            i = j
            if limit and n >= limit:
                return n
    return n

def split_doc_sections(text, min_body=30):
    """把一份 markdown 切成 [(标题, 正文)]。**任一级标题都断段**。

    为什么必须这样切：`## 11. SDK 通道` 底下挂着 `### 11.9 / 11.10 / 11.13`。
    如果只在 `##` 处断段，这三个子节会被并进 §11 的正文，再被 600 字截断吞掉——
    2026-11-13 实测 docs/CURSOR-MODELS.md 就是这样丢了三条关键结论（1.8M 的成因
    与两个修法），导致诊断时检索层完全查不到。

    跳过 YAML front matter；正文短于 min_body 的段视为「只有标题」，不收。
    抽成纯函数是为了可测（tests/test_mem0_pipeline.py 直接喂字符串）。
    """
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if 0 < end < 4000:
            text = text[end + 4:]
    lines = text.split("\n")
    out = []
    i = 0
    while i < len(lines):
        if not (lines[i].startswith("## ") or lines[i].startswith("### ")):
            i += 1
            continue
        lvl = len(lines[i]) - len(lines[i].lstrip("#"))
        title = lines[i][lvl:].strip()
        j = i + 1
        body_lines = []
        while j < len(lines):
            if lines[j].startswith("#"):
                break
            body_lines.append(lines[j])
            j += 1
        body = "\n".join(body_lines).strip()
        clean = re.sub(r"\n{3,}", "\n\n", body).strip()
        if len(clean) >= min_body:
            out.append((title, clean))
        i = j
    return out

def src_docs(st, limit, dry):
    """docs/**/*.md（设计/分析/踩坑文档）→ mem0：每个 ## / ### 段一条事实。

    2026-11-13 教训：CURSOR-MODELS.md 里早就写了「1.8M 是网关 agent 历史累积」
    和两个修法，但 docs/ 从来不在抽取源里 ⇒ 检索层搜不到 ⇒ 诊断时只能从原始数据
    反推，推出已被修复的旧病因。总裁令：「知识是全部有信息的知识」，不是只抽踩坑。
    段正文截 600 字控制体积；YAML front matter 与空段跳过；hash 去重、增量补齐。
    """
    import glob as _g
    n = 0
    files = sorted(_g.glob(f"{BASE}/docs/**/*.md", recursive=True))
    for p in files:
        rel = os.path.relpath(p, BASE)
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        for title, clean in split_doc_sections(text):
            fact = f"【doc·{rel}】{title} — {clean[:600]}"
            r = write_fact(
                fact, ["doc", rel],
                st=st, dry=dry, near=False,
                hset="docs_hashes", scope="shared",
                metadata={"source": "docs", "path": rel},
            )
            if r in ("added", "would-add"):
                print(f"  [{r}] {fact[:80]}")
                n += 1
            if limit and n >= limit:
                return n
    return n

def src_reports(st, limit, dry):
    """reports/**/*.md → mem0：每个 ## / ### 段一条事实，tag=report。

    2026-11-13：infra-health 测得 1346 篇报告入库 0。分析根因全部游离在检索外。
    与 src_docs 同切法；单独 reports_hashes 断点；metadata.source/path 保证可溯源。
    """
    import glob as _g
    n = 0
    files = sorted(_g.glob(f"{BASE}/reports/**/*.md", recursive=True))
    for p in files:
        rel = os.path.relpath(p, BASE)
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        if len(text) > 400000:
            continue
        for title, clean in split_doc_sections(text):
            fact = f"【report·{rel}】{title} — {clean[:600]}"
            r = write_fact(
                fact, ["report", rel],
                st=st, dry=dry, near=False,
                hset="reports_hashes", scope="shared",
                metadata={"source": "reports", "path": rel},
            )
            if r in ("added", "would-add"):
                print(f"  [{r}] {fact[:80]}")
                n += 1
            if limit and n >= limit:
                return n
    return n

# ---------- 27B 抽取（低频） ----------
SYS = ("你是记忆抽取器。从这段总裁发言中抽取可长期复用的事实/决定/规则，"
       "输出 JSON 数组，每项 {\"fact\":\"完整独立的一句话\",\"tags\":[\"类别\"],\"pinned\":false}。"
       "只抽长期有效的，不抽临时任务进度。没有则输出 []。不要输出任何解释。")

def llm_extract(text):
    body = json.dumps({
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "temperature": 0,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{"role": "system", "content": SYS},
                     {"role": "user", "content": text[:1500]}],
    }).encode()
    req = urllib.request.Request(LLM, data=body, headers={"content-type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read().decode())
    choice = (d.get("choices") or [{}])[0]
    finish = str(choice.get("finish_reason") or "")
    msg = choice.get("message") or {}
    # 只解析 content，不把 reasoning 当 JSON
    out = msg.get("content") or ""
    if finish == "length":
        raise RuntimeError(f"finish_reason=length content_chars={len(out)}")
    m = re.search(r"\[[\s\S]*\]", out)
    items = json.loads(m.group(0)) if m else []
    return items, time.time() - t0

KW = re.compile(r"(裁定|决定|定了|就按|以后|不许|禁止|必须|同意|批准|改为|改成|不要|别)")

def _read_session_text(path):
    raw = open(path, "rb").read()
    if path.endswith(".zstd"):
        import zstandard, io
        return zstandard.ZstdDecompressor().stream_reader(
            io.BytesIO(raw), read_across_frames=True
        ).read().decode("utf-8", "replace")
    return raw.decode("utf-8", "replace")


def _president_msg_id(path, line, text):
    return hashlib.sha256(f"{path}\n{line}".encode("utf-8", "replace")).hexdigest()[:24]


def src_president(st, limit, dry):
    """按消息 id 记账，不再用排序后的计数游标。

    返回 (写入条数, 本轮是否出现 llm-fail)。
    连续失败 QUARANTINE_AFTER 次后隔离该条，继续抽后面的正常消息。
    """
    fail_counts = st.setdefault("president_fail", {})
    quarantined = set(st.get("president_quarantine") or [])
    n = 0
    llm_failed = False
    src_president.llm_failed = False
    # 旧计数游标一次性迁到消息 id：只把「旧口径已成功处理」的前 N 条标 seen，
    # 卡住的下一条留给新参数重试。测试用空 state，不走这条。
    if "president_seen" not in st and int((st.get("cursors") or {}).get("president") or 0) > 0 and not dry:
        legacy_n = int(st["cursors"]["president"])
        migrated = []
        seen_legacy = 0
        for p in sorted(glob.glob(SESSION_GLOB)):
            if os.path.getsize(p) > 60 * 1024 * 1024:
                continue
            try:
                txt = _read_session_text(p)
            except Exception:
                continue
            for line in txt.splitlines():
                if '"user/message"' not in line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("type") != "user/message":
                    continue
                d0 = o.get("data") or {}
                if (d0.get("source") or {}).get("kind") != "user":
                    continue
                s = "".join(c.get("text", "") for c in (d0.get("content") or []) if c.get("type") == "text")
                if len(s) < 10 or len(s) > 800 or not KW.search(s):
                    continue
                seen_legacy += 1
                if seen_legacy <= legacy_n:
                    migrated.append(_president_msg_id(p, line, s))
        st["president_seen"] = migrated
        st["president_cursor_legacy"] = legacy_n
        save_state(st)
        print(f"  [migrate] legacy cursor {legacy_n} -> {len(migrated)} message ids")
    seen_ids = set(st.get("president_seen") or [])
    for p in sorted(glob.glob(SESSION_GLOB)):
        if os.path.getsize(p) > 60 * 1024 * 1024:
            continue
        try:
            txt = _read_session_text(p)
        except Exception:
            continue
        for line in txt.splitlines():
            if '"user/message"' not in line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("type") != "user/message":
                continue
            d0 = o.get("data") or {}
            src_kind = str((d0.get("source") or {}).get("kind") or "")
            if src_kind and src_kind != "user":
                continue
            s = "".join(c.get("text", "") for c in (d0.get("content") or []) if c.get("type") == "text")
            if AG_CHAT_MARK.search(s):
                continue
            if len(s) < 10 or len(s) > 800 or not KW.search(s):
                continue
            mid = _president_msg_id(p, line, s)
            if mid in seen_ids or mid in quarantined:
                continue
            if dry:
                print(f"  [would-extract] {s[:70]}")
                n += 1
            else:
                try:
                    items, dt = llm_extract(s)
                except Exception as e:
                    llm_failed = True
                    fail_counts[mid] = int(fail_counts.get(mid) or 0) + 1
                    print(f"  [llm-fail] id={mid} n={fail_counts[mid]} {e}")
                    if fail_counts[mid] >= QUARANTINE_AFTER:
                        quarantined.add(mid)
                        seen_ids.add(mid)
                        st["president_quarantine"] = sorted(quarantined)
                        st["president_seen"] = sorted(seen_ids)
                        st["president_fail"] = fail_counts
                        save_state(st)
                        print(f"  [quarantine] id={mid} after {fail_counts[mid]} fails")
                        continue
                    st["president_fail"] = fail_counts
                    save_state(st)
                    src_president.llm_failed = True
                    return n
                print(f"  [llm {dt:.0f}s] {len(items)} 条 ← {s[:40]}")
                for it in items:
                    r = write_fact(it.get("fact", ""), [str(t) for t in (it.get("tags") or ["president"])],
                                   bool(it.get("pinned")), st=st, dry=dry)
                    print(f"     [{r}] {str(it.get('fact'))[:60]}")
                    n += 1
                seen_ids.add(mid)
                fail_counts.pop(mid, None)
                st["president_seen"] = sorted(seen_ids)
                st["president_fail"] = fail_counts
                st["president_quarantine"] = sorted(quarantined)
                save_state(st)
            if limit and n >= limit:
                src_president.llm_failed = llm_failed
                return n
    src_president.llm_failed = llm_failed
    return n

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="all",
                    choices=["all", "claims", "tasks", "lessons", "rulings",
                             "president", "recent", "docs", "reports"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    st = load_state()
    fn = {"claims": src_claims, "tasks": src_tasks, "lessons": src_lessons,
          "rulings": src_rulings, "president": src_president,
          "recent": src_recent, "docs": src_docs, "reports": src_reports}
    total = 0
    rc = 0
    src_president.llm_failed = False
    for name in (fn if a.source == "all" else [a.source]):
        print(f"== {name}")
        try:
            total += fn[name](st, a.limit, a.dry_run) or 0
        except Exception as e:
            print(f"  [error] {name}: {e}")
            rc = 1
        save_state(st)
    if getattr(src_president, "llm_failed", False):
        rc = 1
        print("  [llm-fail] 本轮有模型调用失败，rc=1")
    print(f"\n完成，处理 {total} 条（dry={a.dry_run}）")
    return rc

if __name__ == "__main__":
    sys.exit(main())
