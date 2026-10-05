#!/usr/bin/env python3
"""入站接收器测试：challenge / 明文事件 / 非法批复（fail-closed）。"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "src", "integrations", "feishu"))
import inbound  # noqa: E402


class TestInbound(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
        self.tmp.close()
        inbound.REGISTRY = self.tmp.name

    def tearDown(self):
        os.unlink(self.tmp.name)

    def test_challenge_echo(self):
        self.assertEqual(inbound.handle_payload('{"challenge":"abc"}', "", ""), {"challenge": "abc"})

    def test_valid_event_writes_registry(self):
        body = json.dumps({"event": {"message_id": "m1",
                                     "sender": {"sender_id": {"open_id": "ou_x"}},
                                     "message": {"content": json.dumps({"text": "批复 OR-SAG-001 Go"})}}})
        r = inbound.handle_payload(body, "", "")
        self.assertTrue(r["ok"])
        self.assertEqual(r["verdict"], "Go")
        lines = open(self.tmp.name, encoding="utf-8").read().strip().splitlines()
        self.assertEqual(len(lines), 1)
        rec = json.loads(lines[0])
        self.assertEqual(rec["orId"], "OR-SAG-001")
        self.assertEqual(rec["actor"], "ou_x")

    def test_invalid_event_not_written(self):
        body = json.dumps({"event": {"message_id": "m2",
                                     "sender": {"sender_id": {"open_id": "ou_x"}},
                                     "message": {"content": json.dumps({"text": "看着不错"})}}})
        r = inbound.handle_payload(body, "", "")
        self.assertFalse(r["ok"])
        self.assertEqual(open(self.tmp.name, encoding="utf-8").read().strip(), "")

    def test_extract_text_plain_string(self):
        self.assertEqual(inbound.extract_text({"message": {"content": "hello"}}), "hello")

    def test_extract_text_empty(self):
        self.assertEqual(inbound.extract_text(None), "")


if __name__ == "__main__":
    unittest.main()
