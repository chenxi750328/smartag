#!/usr/bin/env python3
"""Feishu (飞书) API client for SmartAG 评审/总裁通道.

Credentials come from env (FEISHU_APP_ID / FEISHU_APP_SECRET) or a local
gitignored file data/feishu-config.json. Never hardcode secrets.
"""
import json
import os
import time
import urllib.request

API_BASE = "https://open.feishu.cn/open-apis"
CONFIG_FILE = os.environ.get(
    "FEISHU_CONFIG",
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
                 "data", "feishu-config.json"),
)
PROXY = os.environ.get("FEISHU_PROXY") or os.environ.get("GATEWAY_UPSTREAM_PROXY")


class FeishuError(Exception):
    pass


def load_config():
    app_id = os.environ.get("FEISHU_APP_ID")
    app_secret = os.environ.get("FEISHU_APP_SECRET")
    if app_id and app_secret:
        return {"app_id": app_id, "app_secret": app_secret,
                "target_user": os.environ.get("FEISHU_TARGET_USER", "")}
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, encoding="utf-8") as f:
            return json.load(f)
    raise FeishuError("no Feishu credentials: set FEISHU_APP_ID/FEISHU_APP_SECRET or %s" % CONFIG_FILE)


class FeishuClient:
    def __init__(self, config=None):
        self.config = config or load_config()
        self.token = None
        self.token_exp = 0

    def _opener(self):
        if PROXY:
            return urllib.request.build_opener(urllib.request.ProxyHandler({"https": PROXY, "http": PROXY}))
        return urllib.request.build_opener()

    def auth(self):
        if self.token and self.token_exp > time.time() + 60:
            return self.token
        body = json.dumps({"app_id": self.config["app_id"], "app_secret": self.config["app_secret"]}).encode()
        req = urllib.request.Request(API_BASE + "/auth/v3/tenant_access_token/internal",
                                     data=body, headers={"Content-Type": "application/json"})
        resp = json.loads(self._opener().open(req, timeout=20).read())
        if resp.get("code") != 0:
            raise FeishuError("auth failed: %s" % resp.get("msg"))
        self.token = resp["tenant_access_token"]
        self.token_exp = time.time() + resp.get("expire", 1800)
        return self.token

    def _call(self, path, payload=None, method="POST", params=None):
        url = API_BASE + path
        if params:
            url += "?" + "&".join("%s=%s" % (k, v) for k, v in params.items())
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method,
                                     headers={"Content-Type": "application/json",
                                             "Authorization": "Bearer " + self.auth()})
        resp = json.loads(self._opener().open(req, timeout=20).read())
        if resp.get("code") != 0:
            raise FeishuError("%s -> code=%s msg=%s" % (path, resp.get("code"), resp.get("msg")))
        return resp

    def send_text(self, user_id, text):
        return self._call("/im/v1/messages",
                          {"msg_type": "text",
                           "content": json.dumps({"text": text}, ensure_ascii=False)},
                          params={"receive_id_type": "user_id", "receive_id": user_id})

    def send_card(self, user_id, title, markdown):
        card = {"config": {"wide_screen_mode": True},
                "header": {"title": title},
                "elements": [{"tag": "markdown", "content": markdown}]}
        return self._call("/im/v1/messages",
                          {"msg_type": "interactive",
                           "content": json.dumps(card, ensure_ascii=False)},
                          params={"receive_id_type": "user_id", "receive_id": user_id})

    def list_user_messages(self, user_id, page_size=20):
        """Direct messages between the app and a user (poll, no public webhook needed)."""
        return self._call("/im/v1/messages", method="GET",
                          params={"receive_type": "user_id", "receiver_id": user_id,
                                  "page_size": page_size, "sort_type": "desc"})
