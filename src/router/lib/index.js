/**
 * @vcompany/dsh-subagent-route — host 端（0.2 双模块契约的 root export）
 *
 * 目的：DSH 子代理面板只显示 title/token/时长，看不到 provider / model / contextWindow。
 * 本插件折叠会话事件，把路由事实落到 8300 账本（data/subagent-routes.json），
 * 浏览器端 ./client 面板读取渲染。
 *
 * 事件来源（实测会话 v4 日志）：
 *   request/header   → data.header.config.{provider,model,maxTokens}
 *   request/context  → data.{provider,model,contextWindow}
 *   subagent/descriptor → 子代理身份（label/parent）
 *   assistant/message   → data.usage.{inputTokens,outputTokens}
 *
 * 回滚：dsh plugin --profile web remove @vcompany/dsh-subagent-route
 */

/* 0.2 契约：host 半要访问的服务必须声明在模块级 inject，否则 ctx.<service> 抛
   "cannot get property ... without inject" */
export const inject = ["tools"];
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import zlib from "node:zlib";

const OUT = "/home/cx/dptest/reviews-site/data/subagent-routes.json";
// TSK-DEL-1128：默认路径由 SESSIONS / DSH_HOME 环境变量推导（缺省 ~/.dsh-02），不硬编码绝对路径
const SESSIONS_ROOT = process.env.SESSIONS
  || path.join(process.env.DSH_HOME || path.join(os.homedir(), ".dsh-02"), "sessions");
const FLUSH_MS = 5000;

const routes = new Map();
let dirty = false;
let timer = null;

function fold(state, event) {
  const t = event && event.type;
  const d = (event && event.data) || {};
  if (event && event.time) {
    state.lastActivity = Math.max(state.lastActivity || 0, event.time);
    state.firstActivity = state.firstActivity ? Math.min(state.firstActivity, event.time) : event.time;
  }
  if (t === "session") {
    // 会话首行：身份与父子关系
    if (d.parentSession) state.parent = String(d.parentSession).replace(/^session-/, "");
    if (d.createdAt) state.createdAt = d.createdAt;
    if (d.delegationDepth != null) state.delegationDepth = d.delegationDepth;
    if (d.origin) state.origin = d.origin;
    if (d.type) state.sessionType = d.type;
    if (d.agentPreset) state.agentPreset = d.agentPreset;
  }
  if (t === "request/header") {
    const c = (d.header && d.header.config) || {};
    if (c.provider) state.provider = c.provider;
    if (c.model) state.model = c.model;
    if (c.maxTokens) state.maxTokens = c.maxTokens;
    if (c.reasoningEffort) state.reasoningEffort = c.reasoningEffort;
  } else if (t === "request/context") {
    if (d.provider) state.provider = d.provider;
    if (d.model) state.model = d.model;
    if (d.contextWindow) state.contextWindow = d.contextWindow;
  } else if (t === "subagent/descriptor") {
    state.isSubagent = true;
    if (d.label) state.label = d.label;
    if (d.parentSessionId) state.parent = String(d.parentSessionId).replace(/^session-/, "");
    if (d.mode) state.mode = d.mode;
  } else if (t === "assistant/message") {
    const u = d.usage || d;
    if (u && u.inputTokens != null) {
      state.requests = (state.requests || 0) + 1;
      state.inputTokens = (state.inputTokens || 0) + (u.inputTokens || 0);
      state.outputTokens = (state.outputTokens || 0) + (u.outputTokens || 0);
      // totalTokens ≈ 该请求的上下文占用；取峰值（request/context 只在首请求出现一次）
      const total = u.totalTokens ?? u.inputTokens;
      state.contextInUse = Math.max(state.contextInUse || 0, total || 0);
      state.lastTotalTokens = total;
    }
  }
  return state;
}

function flush() {
  const now = Date.now();
  const arr = [...routes.entries()].map(([id, r]) => ({ sessionId: id, ...r, updatedAt: now }));
  try {
    fs.writeFileSync(OUT, JSON.stringify(arr, null, 1));
    dirty = false;
  } catch (e) {
    console.error("[subagent-route] write failed:", e.message);
  }
}

function seedFromDisk() {
  let dirs;
  try { dirs = fs.readdirSync(SESSIONS_ROOT); } catch { return; }
  let seeded = 0;
  for (const cwdDir of dirs) {
    let sessions;
    try { sessions = fs.readdirSync(SESSIONS_ROOT + "/" + cwdDir); } catch { continue; }
    for (const name of sessions) {
      const sid = name.replace(/^session-/, "");
      const dir = SESSIONS_ROOT + "/" + cwdDir + "/" + name;
      // 不同版本会话日志文件名不同：v4 与旧版都尝试
      let raw = null;
      for (const fn of ["session.v4.jsonl.zstd", "session.jsonl.zstd"]) {
        try { raw = fs.readFileSync(dir + "/" + fn); break; } catch { /* 换下一个 */ }
      }
      if (!raw) continue;
      if (raw.length > 8 * 1024 * 1024) continue; // 超大会话跳过，避免启动开销
      let text;
      try {
        // 会话日志是多帧 zstd（追加写入），Node 的 zstdDecompressSync 只解第一帧 → 逐帧解
        const MAGIC = Buffer.from([0x28, 0xb5, 0x2f, 0xfd]);
        const parts = [];
        let pos = 0;
        while (true) {
          const next = raw.indexOf(MAGIC, pos);
          if (next < 0) break;
          const end = raw.indexOf(MAGIC, next + 4);
          const frame = raw.slice(next, end < 0 ? raw.length : end);
          try { parts.push(zlib.zstdDecompressSync(frame).toString("utf-8")); } catch { /* 帧损坏，跳过 */ }
          pos = next + 4;
        }
        text = parts.join("\n");
      } catch { continue; }
      const st = routes.get(sid) || {};
      let n = 0;
      for (const line of text.split("\n")) {
        if (++n > 2000) break;
        let e;
        try { e = JSON.parse(line); } catch { continue; }
        fold(st, e);
      }
      routes.set(sid, st);
      seeded++;
    }
  }
  if (seeded) console.log("[subagent-route] seeded " + seeded + " sessions from disk");
}

/* ---------- 两阶段分档：启发式预判 + 歧义时本地 LLM 裁决 ---------- */
const DECISIONS_FILE = "/home/cx/dptest/reviews-site/data/routing-decisions.jsonl";
const RUBRIC = "You are a task-tier classifier for an agent team. Backends: local (strata/qwen3.8-flash-next, "
  + "single sequence, ~100 tok/s, free), cursor (Cursor subscription frontier models: claude-sonnet-5, kimi-k3-high, "
  + "composer-2.5, gemini-3.7-flash — current default for standard/complex), deepseek (flash cheap, pro expensive "
  + "— retired as default per president ruling 2026-10-09). Rules: trivial = one command/probe/fact lookup, <200 chars, no code change. "
  + "complex = cross-module design, architecture, multi-file debugging, long-document synthesis, multi-hop reasoning. "
  + "standard = everything bounded but multi-step. Reply ONLY JSON: "
  + '{"tier":"trivial|standard|complex","backend":"local|flash|pro|cursor","confidence":0.0-1.0,"reason":"<=60 chars"}';

/* JS \b 是 ASCII 词边界，中文字符不算 \w → 中文关键词不能包在 \b(...) 里，否则永远不匹配 */
const DESIGN_VERBS = /\b(architect|design|refactor|debug|analyze|analyse|evaluate|trace|root cause|audit)\b|跨模块|架构|重构|根因|评审|追溯|设计/i;
const tierCache = new Map();
const decisions = [];

function stripContext(text) {
  return String(text || "")
    .replace(/<system-reminder>[\s\S]*?<\/system-reminder>/g, "")
    .replace(/Current runtime context\.[\s\S]*?(?=\n\n)/, "")
    .trim();
}

function heuristicTier(task) {
  const t = stripContext(task);
  const len = t.length;
  const hasCode = t.includes("```");
  if (len < 200 && !hasCode && !DESIGN_VERBS.test(t)) return { tier: "trivial", by: "heuristic", ambiguous: false };
  if (len >= 1200 || (hasCode && DESIGN_VERBS.test(t))) return { tier: "complex", by: "heuristic", ambiguous: false };
  return { tier: "standard", by: "heuristic", ambiguous: true };
}

async function llmTier(task, woType) {
  /* 直接调本地 Strata（Node 18+ 有全局 fetch），避免依赖 harness llm 流的内部形状 */
  const res = await fetch("http://127.0.0.1:8080/v1/chat/completions", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: "Bearer local" },
    body: JSON.stringify({
      model: "qwen3.8-flash-next-q2_0",
      messages: [{ role: "user", content: RUBRIC + "\nTask: " + String(task).slice(0, 1200) + (woType ? "\nWO type: " + woType : "") }],
      max_tokens: 400,
      temperature: 0
    })
  });
  const data = await res.json();
  const msg = (data.choices?.[0]?.message) || {};
  const text = msg.content || msg.reasoning_content || "";
  const m = text.match(/\{[\s\S]*\}/);
  if (!m) throw new Error("classifier returned no JSON");
  return JSON.parse(m[0]);
}

const BACKEND_POLICY_FILE = "/home/cx/smartag/data/backend-policy.json";
let backendPolicy = null;
function loadBackendPolicy() {
  if (backendPolicy) return backendPolicy;
  try {
    backendPolicy = JSON.parse(require("fs").readFileSync(BACKEND_POLICY_FILE, "utf-8"));
  } catch (e) {
    console.error("[subagent-route] backend-policy 读取失败，回退硬编码：", e.message);
    backendPolicy = null;
  }
  return backendPolicy;
}

function pickBackend(tier) {
  /* 总裁裁定 2026-10-09：deepseek-v4-pro 太贵 → complex/standard 走 Cursor 订阅高级模型。
     真源 = /home/cx/smartag/data/backend-policy.json；读不到才回退旧硬编码。 */
  const pol = loadBackendPolicy();
  if (pol && pol.policy && pol.policy[tier]) return pol.policy[tier];
  if (tier === "trivial") return { provider: "strata", model: "qwen3.8-flash-next-q2_0" };
  if (tier === "complex") return { provider: "deepseek-official", model: "deepseek-v4-pro" };
  return { provider: "deepseek-official", model: "deepseek-v4-flash" };
}

function registerRouter(ctx) {
  if (!ctx || !ctx.tools) {
    console.error("[subagent-route] tools 服务不可用 — route_advice 未注册");
    return;
  }
  ctx.tools.register({
      name: "route_advice",
      description: "Two-stage task-tier classifier for subagent routing: a free heuristic first, and a local "
        + "LLM adjudication only when the heuristic is ambiguous. Returns tier + recommended provider/model. "
        + "Advisory: pass the result explicitly to subagent_model.",
      parameters: {
        task: { type: "string", required: true, description: "The task text to classify." },
        wo_type: { type: "string", description: "Work-order type tag if known (probe/dev/qa/mkt/arch/req)." },
      },
      output: { schema: { type: "object" }, render: (_a, v) => [{ type: "text", text: JSON.stringify(v) }] },
      isConcurrencySafe: () => true,
      async execute(args) {
        const key = String(args.task || "").trim().toLowerCase().replace(/\s+/g, " ").slice(0, 400) + "|" + (args.wo_type || "");
        const cached = tierCache.get(key);
        if (cached) return { ...cached, cached: true };
        const h = heuristicTier(args.task);
        let final = h;
        if (h.ambiguous) {
          try {
            const l = await llmTier(args.task, args.wo_type);
            final = { tier: l.tier || h.tier, by: "llm", confidence: l.confidence, reason: l.reason };
          } catch (e) {
            final = { ...h, by: "heuristic-fallback", note: "llm adjudication failed: " + e.message };
          }
        }
        const rec = { ...final, provider: pickBackend(final.tier).provider, model: pickBackend(final.tier).model, ts: Date.now() };
        tierCache.set(key, rec);
        decisions.push(rec);
        try {
          fs.writeFileSync(DECISIONS_FILE, decisions.map((d) => JSON.stringify(d)).join("\n"));
        } catch (e) { /* 观测写失败不影响决策 */ }
        return rec;
      },
  });
  console.log("[subagent-route] route_advice tool registered");
}

function apply(ctx) {
  // 重启后内存 Map 为空：从账本文件回种，避免丢失已采集的 contextWindow 等字段
  try {
    const prev = JSON.parse(fs.readFileSync(OUT, "utf-8"));
    if (Array.isArray(prev)) for (const r of prev) routes.set(String(r.sessionId).replace(/^session-/, ""), r);
  } catch (e) { /* 首次运行或文件损坏，忽略 */ }
  // 冷会话（含已退场的子代理）不会产生事件：从磁盘会话日志回种，否则面板/芯片显示「未采集」
  seedFromDisk();
  if (!ctx || typeof ctx.on !== "function") {
    console.error("[subagent-route] ctx.on unavailable — 面板将显示空账本");
    return;
  }
  ctx.on("session/event", (session, event) => {
    const rawId = typeof session === "string" ? session : (session && session.id);
    if (!rawId) return;
    const id = String(rawId).replace(/^session-/, "");
    const st = routes.get(id) || {};
    routes.set(id, fold(st, event));
    dirty = true;
    if (timer === null) {
      timer = setTimeout(() => {
        timer = null;
        if (dirty) flush();
      }, FLUSH_MS);
    }
  });
  console.log("[subagent-route] host hook installed, ledger=" + OUT);
  try {
    registerRouter(ctx);
  } catch (e) {
    console.error("[subagent-route] route_advice registration failed:", e.message);
  }
}

export { apply };
