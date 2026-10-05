#!/usr/bin/env python3
"""SmartAG 自包含飞书客户端（不依赖 OpenClaw）。

两种传输：
  A. 应用 API（tenant_access_token）——需要 im:message:send_as_bot 等权限
  B. 群自定义 bot webhook——无需权限，只需 webhook URL

凭据来源：env FEISHU_APP_ID/FEISHU_APP_SECRET/FEISHU_WEBHOOK_URL，
或 data/feishu-config.json（已 gitignore）。
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

API_BASE = "https://open.feishu.cn/open-apis"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CONFIG_FILE = os.environ.get("FEISHU_CONFIG", os.path.join(ROOT, "data", "feishu-config.json"))
PROXY = os.environ.get("FEISHU_PROXY") or os.environ.get("GATEWAY_UPSTREAM_PROXY")


class FeishuError(Exception):
    pass


def load_config():
    cfg = {}
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, encoding="utf-8") as f:
            cfg = json.load(f)
    cfg.setdefault("app_id", os.environ.get("FEISHU_APP_ID", ""))
    cfg.setdefault("app_secret", os.environ.get("FEISHU_APP_SECRET", ""))
    cfg.setdefault("webhook_url", os.environ.get("FEISHU_WEBHOOK_URL", ""))
    cfg.setdefault("encrypt_key", os.environ.get("FEISHU_ENCRYPT_KEY", ""))
    cfg.setdefault("target_user", os.environ.get("FEISHU_TARGET_USER", ""))
    cfg.setdefault("actor", os.environ.get("FEISHU_VERDICT_ACTOR", "human-vp-cursor"))
    return cfg


class FeishuClient:
    def __init__(self, config=None):
        self.config = config or load_config()
        self._token = None
        self._exp = 0
        self._chat_id = None

    def _opener(self):
        if PROXY:
            return urllib.request.build_opener(urllib.request.ProxyHandler({"https": PROXY, "http": PROXY}))
        return urllib.request.build_opener()

    def auth(self):
        if not self.config.get("app_id") or not self.config.get("app_secret"):
            raise FeishuError("missing app_id/app_secret")
        if self._token and self._exp > time.time() + 60:
            return self._token
        body = json.dumps({"app_id": self.config["app_id"], "app_secret": self.config["app_secret"]}).encode()
        req = urllib.request.Request(API_BASE + "/auth/v3/tenant_access_token/internal",
                                     data=body, headers={"Content-Type": "application/json"})
        resp = json.loads(self._opener().open(req, timeout=20).read())
        if resp.get("code") != 0:
            raise FeishuError("auth failed: %s" % resp.get("msg"))
        self._token = resp["tenant_access_token"]
        self._exp = time.time() + resp.get("expire", 1800)
        return self._token

    def _call(self, path, payload=None, method="POST", params=None):
        url = API_BASE + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method,
                                     headers={"Content-Type": "application/json",
                                             "Authorization": "Bearer " + self.auth()})
        try:
            resp = json.loads(self._opener().open(req, timeout=20).read())
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:300]
            raise FeishuError("HTTP %s: %s" % (e.code, body))
        if resp.get("code") != 0:
            raise FeishuError("code=%s msg=%s" % (resp.get("code"), resp.get("msg")))
        return resp

    # ---- 传输 A：应用 API ----
    def send_text(self, receive_id, text, receive_id_type="open_id"):
        return self._call("/im/v1/messages",
                          {"msg_type": "text", "content": json.dumps({"text": text}, ensure_ascii=False)},
                          params={"receive_id_type": receive_id_type, "receive_id": receive_id})

    def send_card(self, receive_id, title, markdown, receive_id_type="open_id"):
        card = {"config": {"wide_screen_mode": True},
                "header": {"title": title},
                "elements": [{"tag": "markdown", "content": markdown}]}
        return self._call("/im/v1/messages",
                          {"msg_type": "interactive", "content": json.dumps(card, ensure_ascii=False)},
                          params={"receive_id_type": receive_id_type, "receive_id": receive_id})

    def create_p2p_chat(self, open_id):
        return self._call("/im/v1/chats", {"chat_type": "p2p",
                                           "member_id_type": "open_id",
                                           "members": [open_id]})

    def ensure_chat(self, open_id):
        """返回可用的 chat_id：先尝试已有会话，否则创建 p2p 会话。"""
        if self._chat_id:
            return self._chat_id
        try:
            resp = self.create_p2p_chat(open_id)
            self._chat_id = (resp.get("data") or {}).get("chat_id")
        except FeishuError:
            self._chat_id = None
        return self._chat_id

    def send_to_chat(self, chat_id, text):
        return self._call("/im/v1/messages",
                          {"msg_type": "text", "content": json.dumps({"text": text}, ensure_ascii=False)},
                          params={"receive_id_type": "chat_id", "receive_id": chat_id})

    def user_info(self, open_id):
        return self._call("/contact/v3/users/" + open_id, method="GET")

    # ---- 传输 B：群自定义 bot webhook（无需权限） ----
    def webhook_send(self, text):
        url = self.config.get("webhook_url")
        if not url:
            raise FeishuError("no webhook_url: 在飞书群里添加自定义 bot 后填入 FEISHU_WEBHOOK_URL")
        req = urllib.request.Request(url,
                                     data=json.dumps({"msg_type": "text",
                                                     "content": {"text": text}}, ensure_ascii=False).encode(),
                                     headers={"Content-Type": "application/json"})
        resp = json.loads(self._opener().open(req, timeout=20).read())
        if resp.get("code") != 0:
            raise FeishuError("webhook failed: %s" % resp.get("msg"))
        return resp

    def probe_permissions(self):
        """返回每个端点的可用性，用于诊断缺哪个 scope。"""
        probes = {
            "im:chat:readonly": "/im/v1/chats",
            "im:message:send_as_bot": "/im/v1/messages",
            "contact:user.base:readonly": "/contact/v3/users/" + (self.config.get("target_user") or "me"),
        }
        out = {}
        for scope, path in probes.items():
            try:
                self._call(path, method="GET")
                out[scope] = "ok"
            except FeishuError as e:
                out[scope] = str(e)[:120]
        return out
