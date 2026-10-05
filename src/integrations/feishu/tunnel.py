#!/usr/bin/env python3
"""暴露入站接收器（cloudflared quick tunnel）。

用法:
  python3 tunnel.py                # 启动，打印公网 URL
  python3 tunnel.py --verify       # 启动后自测 challenge 回显

注意：quick tunnel 是临时公网端点；生产应用 named tunnel + 认证。
"""
import argparse
import json
import os
import re
import subprocess
import time
import urllib.request

LOG = "/tmp/smartag-tunnel.log"


def find_url(path=LOG):
    try:
        with open(path, encoding="utf-8") as f:
            m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", f.read())
        return m.group(0) if m else None
    except OSError:
        return None


def verify(url):
    req = urllib.request.Request(url + "/", data=b'{"challenge":"self-test"}',
                                 headers={"Content-Type": "application/json"})
    try:
        resp = json.loads(urllib.request.urlopen(req, timeout=15).read())
        return {"ok": resp.get("challenge") == "self-test", "response": resp}
    except Exception as e:
        return {"ok": False, "error": str(e)[:150]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8401)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()

    env = dict(os.environ)
    proxy = os.environ.get("FEISHU_PROXY") or os.environ.get("GATEWAY_UPSTREAM_PROXY")
    if proxy:
        env["HTTPS_PROXY"] = proxy

    with open(LOG, "w") as f:
        proc = subprocess.Popen(["cloudflared", "tunnel", "--url", "http://127.0.0.1:%d" % args.port],
                                stdout=f, stderr=subprocess.STDOUT, env=env)

    url = None
    for _ in range(30):
        time.sleep(1)
        url = find_url()
        if url:
            break
    print(json.dumps({"pid": proc.pid, "url": url,
                      "verified": verify(url) if (url and args.verify) else None},
                     ensure_ascii=False))
    return 0 if url else 1


if __name__ == "__main__":
    raise SystemExit(main())
