#!/usr/bin/env python3
"""飞书事件接收器（入站批复）。

标准 Feishu 事件协议：
  1. URL 验证：POST {"challenge": "..."} → 原样返回 challenge
  2. 事件：{"event": {...}} 或加密 {"encrypt": "<base64>"}
     加密 = AES-256-CBC，key = md5(encrypt_key)，IV = 密文前 16 字节

运行:
  python3 inbound.py --port 8401
然后把 Feishu 应用的「请求地址」指向该端点（经 tunnel 暴露）。

fail-closed：无法解析的批复一律拒绝并记录，不猜测。
"""
import argparse
import base64
import hashlib
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from approval_parser import parse_approval  # noqa: E402

REGISTRY = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
                        "data", "verdict-registry.jsonl")


def decrypt(encrypt_key, encrypted_b64):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    key = hashlib.md5(encrypt_key.encode()).digest()
    raw = base64.b64decode(encrypted_b64)
    iv, ct = raw[:16], raw[16:]
    decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    padded = decryptor.update(ct) + decryptor.finalize()
    pad = padded[-1]
    return padded[:-pad]


def extract_text(event):
    """Feishu im.message.receive_v1 → 文本。"""
    if not isinstance(event, dict):
        return ""
    msg = event.get("message", {})
    content = msg.get("content")
    if isinstance(content, str):
        try:
            content = json.loads(content)
        except Exception:
            return content
    if isinstance(content, dict):
        return content.get("text", "")
    return ""


def handle_payload(body, encrypt_key, actor):
    data = json.loads(body)
    if "challenge" in data:
        return {"challenge": data["challenge"]}
    if encrypt_key and "encrypt" in data:
        data = json.loads(decrypt(encrypt_key, data["encrypt"]))
    event = data.get("event") or data
    sender = ((event.get("sender") or {}).get("sender_id") or {}).get("open_id", "")
    text = extract_text(event)
    rec = parse_approval(text, actor or sender)
    rec["ts"] = int(time.time())
    rec["source"] = "feishu-event"
    rec["message_id"] = event.get("message_id")
    if rec["ok"]:
        with open(REGISTRY, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": rec["ok"], "verdict": rec.get("verdict"), "reason": rec.get("reason")}


class Handler(BaseHTTPRequestHandler):
    encrypt_key = ""
    actor = ""

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8")
        try:
            result = handle_payload(body, self.encrypt_key, self.actor)
        except Exception as e:
            result = {"ok": False, "reason": "receiver error: %s" % e}
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result, ensure_ascii=False).encode())

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"ok": True, "service": "smartag-feishu-inbound"}).encode())

    def log_message(self, fmt, *args):
        sys.stderr.write("[inbound] " + (fmt % args) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8401)
    ap.add_argument("--encrypt-key", default=os.environ.get("FEISHU_ENCRYPT_KEY", ""))
    ap.add_argument("--actor", default=os.environ.get("FEISHU_VERDICT_ACTOR", ""))
    args = ap.parse_args()
    Handler.encrypt_key = args.encrypt_key
    Handler.actor = args.actor
    print("listening on :%d (encrypt_key=%s)" % (args.port, "set" if args.encrypt_key else "none"))
    HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
