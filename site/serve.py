#!/usr/bin/env python3
"""
SmartAG 度量面板（默认 8300）
=============================
端点：
  /api/metrics     成本/延迟/分档/verdict 汇总
  /api/routes      会话路由账本
  /api/verdicts    质量判定
  /api/calibration 经验校准结果
  /                单页看板
"""
import csv
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "..", "data")
PORT = int(os.environ.get("SMARTAG_PORT", "8300"))


def rows(path):
    if not os.path.exists(path):
        return []
    out = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def metrics():
    gw = rows(os.path.join(DATA, "gateway-log.jsonl"))
    dec = rows(os.path.join(DATA, "routing-decisions.jsonl"))
    ver = rows(os.path.join(DATA, "verdicts.log.jsonl"))
    cal = rows(os.path.join(DATA, "calibration.jsonl"))
    gold = []
    gp = os.path.join(DATA, "golden-set.csv")
    if os.path.exists(gp):
        with open(gp, encoding="utf-8") as f:
            gold = list(csv.DictReader(f))
    local = [r for r in gw if r.get("kind") == "local"]
    lat = [r.get("latency_s") for r in gw if r.get("latency_s")]
    tiers = {}
    llm = 0
    for d in dec:
        tiers[d.get("tier") or "unknown"] = tiers.get(d.get("tier") or "unknown", 0) + 1
        if d.get("by") == "llm":
            llm += 1
    labeled = [g for g in gold if g.get("human_tier")]
    hits = sum(1 for g in labeled if g["human_tier"] == g["heuristic_tier"])
    by_wo = {}
    for v in ver:
        by_wo.setdefault(v.get("wo_id"), []).append(v.get("verdict"))
    return {
        "gateway": {"requests": len(gw),
                    "local_share_pct": round(len(local) / len(gw) * 100, 1) if gw else 0,
                    "avg_latency_s": round(sum(lat) / len(lat), 2) if lat else 0},
        "classifier": {"decisions": len(dec), "tier_dist": tiers,
                       "llm_adjudications": llm,
                       "llm_rate_pct": round(llm / len(dec) * 100, 1) if dec else 0},
        "golden_set": {"total": len(gold), "labeled": len(labeled),
                       "heuristic_accuracy_pct": round(hits / len(labeled) * 100, 1) if labeled else None},
        "calibration_calls": len(cal),
        "verdicts": {"total": len(ver), "wos": len(by_wo),
                     "rework": {wo: vs.count("fail") for wo, vs in by_wo.items()}},
    }


class Handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/metrics"):
            return self._json(200, metrics())
        if self.path.startswith("/api/verdicts"):
            return self._json(200, rows(os.path.join(DATA, "verdicts.log.jsonl")))
        if self.path.startswith("/api/calibration"):
            return self._json(200, rows(os.path.join(DATA, "calibration.jsonl")))
        if self.path.startswith("/api/routes"):
            p = os.path.join(DATA, "subagent-routes.json")
            return self._json(200, json.load(open(p, encoding="utf-8")) if os.path.exists(p) else [])
        if self.path in ("/", "/index.html"):
            html = open(os.path.join(ROOT, "index.html"), "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return
        return self._json(404, {"error": "not found"})


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
