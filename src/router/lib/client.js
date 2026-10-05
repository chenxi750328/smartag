/**
 * @vcompany/dsh-subagent-route — 浏览器端（R2，总裁 2026-10-04 纠正）
 *
 * 总裁裁定：后端信息要**直接出现在会话界面**，不是另开一个页面。
 *   ① 会话头部动作区（conversation.session.header.actions）→ 一枚 chip：
 *      provider · model · contextWindow · maxTokens（子代理带「子代理」前缀）
 *   ② 侧栏「子代理后端」面板 → 跨会话总览（lane/负载视图，路由决策用）
 *
 * 数据源：8300 /api/routes（带 CORS）。静态 /data/ 路径不走 _send，无 CORS 头，
 * 浏览器跨端口 fetch 会被拦 —— 这就是 R1 面板 "Failed to fetch" 的根因。
 *
 * 回滚：dsh plugin --profile web remove @vcompany/dsh-subagent-route
 */
window.__ModuleLoader__.load({
  id: "@vcompany/dsh-subagent-route",
  factory: (require) => {
    var module = { exports: {} };
    var exports = module.exports;
    Object.defineProperty(exports, Symbol.toStringTag, { value: "Module" });
    const react = require("react");
    const { useState, useEffect } = react;

    const NS = "subagentRoute";
    const PANEL_ID = "subagent-route-panel";
    const API = "http://127.0.0.1:8300/api/routes";

    function fmt(n) {
      if (n == null) return "—";
      if (n < 1000) return String(n);
      if (n < 1000000) return (n / 1000).toFixed(1) + "K";
      return (n / 1000000).toFixed(2) + "M";
    }

    function timeAgo(ts) {
      if (!ts) return "—";
      const s = Math.max(0, Math.floor((Date.now() - ts) / 1000));
      if (s < 60) return s + "s 前";
      if (s < 3600) return Math.floor(s / 60) + "min 前";
      return Math.floor(s / 3600) + "h 前";
    }

    function routeText(r) {
      if (!r) return "后端：未采集";
      const bits = [];
      if (r.provider) bits.push(r.provider);
      if (r.model) bits.push(r.model);
      if (r.contextWindow) bits.push(fmt(r.contextWindow) + " ctx");
      if (r.contextInUse) bits.push(fmt(r.contextInUse) + " ctx 占用");
      if (r.maxTokens) bits.push(fmt(r.maxTokens) + " out");
      return (r.isSubagent ? "子代理 · " : "") + bits.join(" · ");
    }

    /* ---------- ① 会话头部 chip（子代理界面内直接可见） ---------- */
    function RouteChip({ sessionId }) {
      const [info, setInfo] = useState(null);
      const [err, setErr] = useState(null);
      useEffect(() => {
        let alive = true;
        async function load() {
          try {
            const r = await fetch(API, { cache: "no-store" });
            if (!r.ok) throw new Error("HTTP " + r.status);
            const data = await r.json();
            const want = String(sessionId || "").replace(/^session-/, "");
            const row = (data || []).find((x) => x.sessionId === want);
            if (alive) { setInfo(row || null); setErr(null); }
          } catch (e) {
            if (alive) setErr(e.message);
          }
        }
        load();
        const iv = setInterval(load, 15000);
        return () => { alive = false; clearInterval(iv); };
      }, [sessionId]);

      const text = err ? "后端：不可达(" + err + ")" : routeText(info);
      return react.createElement("div", {
        title: info ? JSON.stringify(info) : text,
        style: {
          fontSize: "11px",
          color: "#445",
          background: "#f4f7fb",
          border: "1px solid #d8e2ee",
          borderRadius: "6px",
          padding: "4px 8px",
          whiteSpace: "nowrap",
          maxWidth: "360px",
          overflow: "hidden",
          textOverflow: "ellipsis"
        }
      }, text);
    }

    /* ---------- ② 侧栏总览面板 ---------- */
    function RouteIcon() {
      return react.createElement("span", { style: { fontSize: "12px" } }, "◉");
    }

    function RoutePage() {
      const [rows, setRows] = useState([]);
      const [err, setErr] = useState(null);
      const [onlySub, setOnlySub] = useState(false);

      async function load() {
        try {
          const r = await fetch(API, { cache: "no-store" });
          if (!r.ok) throw new Error("HTTP " + r.status);
          const data = await r.json();
          setRows(Array.isArray(data) ? data : []);
          setErr(null);
        } catch (e) {
          setErr("账本不可达：" + e.message + "（确认 cog-reviews 服务在 8300）");
        }
      }

      useEffect(() => {
        load();
        const t = setInterval(load, 10000);
        return () => clearInterval(t);
      }, []);

      const list = rows.filter((r) => (onlySub ? r.isSubagent : true))
        .sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));

      const th = { padding: "6px 8px", fontSize: "11px", color: "#556", borderBottom: "1px solid #dcdcdc", textAlign: "left" };
      const td = { padding: "6px 8px", fontSize: "12px", borderBottom: "1px solid #eee" };

      return react.createElement("div", { style: { padding: "14px 16px", maxWidth: "980px" } },
        react.createElement("h2", { style: { margin: "0 0 6px", fontSize: "16px" } }, "会话路由总览"),
        react.createElement("p", { style: { color: "#889", fontSize: "12px", margin: "0 0 10px" } },
          "每个会话实际用的 provider / model / 上下文窗口 / 输出上限，来自会话事件账本（request/header + request/context）。数据每 10 秒刷新。"),
        react.createElement("div", { style: { margin: "0 0 10px" } },
          react.createElement("button", {
            onClick: () => setOnlySub((v) => !v),
            style: { fontSize: "12px", padding: "5px 10px", border: "1px solid #ccc", borderRadius: "6px", background: onlySub ? "#eef6ff" : "#fff" }
          }, onlySub ? "只看子代理 ✓" : "只看子代理")),
        err ? react.createElement("p", { style: { color: "#b33", fontSize: "12px" } }, err) : null,
        react.createElement("table", { style: { width: "100%", borderCollapse: "collapse" } },
          react.createElement("thead", {}, react.createElement("tr", {},
            ["会话", "类型", "主会话", "provider", "model", "contextWindow", "maxTokens", "请求", "in / out", "运行时间", "账本刷新"].map((h) =>
              react.createElement("th", { key: h, style: th }, h)))),
          react.createElement("tbody", {}, list.map((r) =>
            react.createElement("tr", { key: r.sessionId },
              react.createElement("td", { style: td }, r.label || r.sessionId.slice(0, 18)),
              react.createElement("td", { style: td }, r.isSubagent ? "子代理" : "主会话"),
              react.createElement("td", { style: td }, r.parent ? r.parent.slice(0, 12) : "—"),
              react.createElement("td", { style: td }, r.provider || "—"),
              react.createElement("td", { style: td }, r.model || "—"),
              react.createElement("td", { style: td }, fmt(r.contextWindow)),
              react.createElement("td", { style: td }, fmt(r.maxTokens)),
              react.createElement("td", { style: td }, r.requests || 0),
              react.createElement("td", { style: td }, fmt(r.inputTokens) + " / " + fmt(r.outputTokens)),
              react.createElement("td", { style: td }, r.lastActivity ? timeAgo(r.lastActivity) : "—"),
              react.createElement("td", { style: td }, timeAgo(r.updatedAt)))))));
    }

    /* ---------- ①b 父会话头部：列出所有子代理的后端 ---------- */
    function RouteChildrenAction({ sessionId }) {
      const [rows, setRows] = useState([]);
      const [open, setOpen] = useState(false);
      const want = String(sessionId || "").replace(/^session-/, "");
      useEffect(() => {
        let alive = true;
        async function load() {
          try {
            const r = await fetch(API, { cache: "no-store" });
            if (!r.ok) throw new Error("HTTP " + r.status);
            const data = await r.json();
            if (alive) setRows(data || []);
          } catch (e) { if (alive) setRows([]); }
        }
        load();
        const iv = setInterval(load, 15000);
        return () => { alive = false; clearInterval(iv); };
      }, [sessionId]);
      const kids = rows.filter((r) => r.parent === want && r.isSubagent);
      if (!kids.length) return null;
      return react.createElement("div", { style: { display: "flex", gap: "6px", alignItems: "center" } },
        react.createElement("button", {
          onClick: () => setOpen((v) => !v),
          style: { fontSize: "11px", padding: "4px 8px", border: "1px solid #d8e2ee", borderRadius: "6px", background: open ? "#eef6ff" : "#f4f7fb", color: "#445" }
        }, "子代理后端 " + kids.length + (open ? " ▾" : " ▸")),
        open ? react.createElement("div", {
          style: { fontSize: "11px", color: "#445", background: "#fff", border: "1px solid #d8e2ee", borderRadius: "6px", padding: "6px 8px", maxWidth: "420px" }
        }, kids.map((k) => react.createElement("div", { key: k.sessionId, style: { margin: "2px 0" } },
          (k.label || k.sessionId.slice(0, 12)) + " → " + (k.provider || "—") + " · " + (k.model || "—") + " · " + fmt(k.contextWindow) + " ctx · " + fmt(k.maxTokens) + " out · " + (k.requests || 0) + " req · 运行 " + (k.lastActivity ? timeAgo(k.lastActivity) : "—")))) : null);
    }

    /* ---------- ①c 子代理面板内：composer 链上的路由条 ---------- */
    function RouteStrip({ matched }) {
      const sid = matched && matched.sessionId;
      const [info, setInfo] = useState(null);
      useEffect(() => {
        if (!sid) return;
        let alive = true;
        async function load() {
          try {
            const r = await fetch(API, { cache: "no-store" });
            if (!r.ok) throw new Error("HTTP " + r.status);
            const data = await r.json();
            const row = (data || []).find((x) => x.sessionId === sid);
            if (alive) setInfo(row || null);
          } catch (e) { if (alive) setInfo(null); }
        }
        load();
        const iv = setInterval(load, 15000);
        return () => { alive = false; clearInterval(iv); };
      }, [sid]);
      return react.createElement("div", {
        style: {
          font: "11px/18px system-ui",
          color: "#445",
          background: "#f6f8fb",
          border: "1px solid #d8e2ee",
          borderRadius: "6px",
          padding: "6px 10px",
          margin: "0 16px 8px"
        }
      },
        react.createElement("strong", { style: { color: "#223" } }, "后端路由"),
        "  ",
        info ? routeText(info) : "未采集（会话未活跃且磁盘回种失败）",
        info && info.contextInUse ? "  · 上下文占用 " + fmt(info.contextInUse) : "",
        info && info.lastActivity ? "  · 运行 " + timeAgo(info.lastActivity) : "",
        info && info.parent ? "  · 主会话 " + info.parent.slice(0, 12) : "");
    }

    function apply(ctx) {
      ctx.locale.bind(NS);
      ctx.slots.inject("conversation.session.header.actions", () => ctx.slots.register({
        name: "conversation.session.header.actions",
        id: "subagent-route-chip",
        order: 25,
        locale: NS
      }, RouteChip));
      ctx.slots.inject("conversation.session.header.actions", () => ctx.slots.register({
        name: "conversation.session.header.actions",
        id: "subagent-route-children",
        order: 26,
        locale: NS
      }, RouteChildrenAction));
      /* ①c 子代理面板内：conversation.composer 是 chain 槽，追加不替换 */
      ctx.slots.inject("conversation.composer", () => ctx.slots.register({
        name: "conversation.composer",
        id: "subagent-route-strip",
        order: -5,
        locale: NS,
        select: (owner) => (owner && owner.session && owner.session.subagent)
          ? { sessionId: String(owner.session.id || "").replace(/^session-/, "") }
          : null
      }, RouteStrip));
      ctx.slots.inject("sidebar.panellist", () => ctx.slots.register({
        name: "sidebar.panellist",
        id: PANEL_ID,
        order: 45,
        label: () => "子代理后端",
        locale: NS
      }, RouteIcon));
      ctx.slots.inject("main", function* () {
        yield ctx.slots.register({
          name: "main",
          key: PANEL_ID,
          locale: NS,
          inject: () => ({ stage: "R2", ready: true })
        }, RoutePage);
      });
    }

    const inject = ["slots", "locale"];
    exports.NS = NS;
    exports.PANEL_ID = PANEL_ID;
    exports.apply = apply;
    exports.inject = inject;
    return module.exports;
  }
});
