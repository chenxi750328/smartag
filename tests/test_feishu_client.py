#!/usr/bin/env python3
"""推送回退顺序测试：直发 → 建会话 → 群 bot webhook → 明确失败。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "src", "integrations", "feishu"))
from feishu_client import FeishuError  # noqa: E402
from bridge import push  # noqa: E402


class Stub:
    def __init__(self, target="ou_x", webhook=None, direct_err=None, chat=None, chat_err=None):
        self.config = {"target_user": target, "webhook_url": webhook}
        self.direct_err = direct_err
        self.chat = chat
        self.chat_err = chat_err

    def send_card(self, rid, title, text):
        if self.direct_err:
            raise FeishuError(self.direct_err)
        return {"code": 0}

    def ensure_chat(self, rid):
        if self.chat_err:
            raise FeishuError(self.chat_err)
        return self.chat

    def send_to_chat(self, chat_id, text):
        if self.chat_err:
            raise FeishuError(self.chat_err)
        return {"code": 0}

    def webhook_send(self, text):
        if not self.config["webhook_url"]:
            raise FeishuError("no webhook")
        return {"code": 0}


class TestPushFallback(unittest.TestCase):
    def test_direct_success(self):
        r = push(Stub(), "hi")
        self.assertTrue(r["ok"])
        self.assertEqual(r["via"], "app-api-direct")

    def test_chat_fallback(self):
        r = push(Stub(direct_err="invalid receive_id", chat="oc_123"), "hi")
        self.assertTrue(r["ok"])
        self.assertEqual(r["via"], "app-api-chat")

    def test_webhook_fallback(self):
        r = push(Stub(direct_err="invalid receive_id", chat=None, webhook="https://x/hook"), "hi")
        self.assertTrue(r["ok"])
        self.assertEqual(r["via"], "group-bot-webhook")

    def test_all_fail_reports_blockers(self):
        r = push(Stub(direct_err="invalid receive_id", chat_err="im:chat required"), "hi")
        self.assertFalse(r["ok"])
        self.assertIn("direct", r["errors"])
        self.assertIn("im:chat", r["hint"])

    def test_no_target_uses_webhook(self):
        r = push(Stub(target=None, webhook="https://x/hook"), "hi")
        self.assertTrue(r["ok"])
        self.assertEqual(r["via"], "group-bot-webhook")


if __name__ == "__main__":
    unittest.main()
