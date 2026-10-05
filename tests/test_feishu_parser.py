#!/usr/bin/env python3
"""批复解析测试：纯函数 + fail-closed（INV-5）。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "src", "integrations", "feishu"))
from approval_parser import parse_approval  # noqa: E402


class TestApprovalParser(unittest.TestCase):
    def test_president_format(self):
        r = parse_approval("【总裁令·批复 OR-SAG-001 Go】", "human-vp-cursor")
        self.assertTrue(r["ok"])
        self.assertEqual(r["verdict"], "Go")
        self.assertEqual(r["orId"], "OR-SAG-001")

    def test_plain_reply(self):
        r = parse_approval("批复 OR-SAG-003 No-Go 分档不可靠", "vp")
        self.assertTrue(r["ok"])
        self.assertEqual(r["verdict"], "No-Go")

    def test_conditional(self):
        r = parse_approval("OR-SAG-005 有条件，先补 outbox", "vp")
        self.assertTrue(r["ok"])
        self.assertEqual(r["verdict"], "Conditional")

    def test_no_verdict_rejected(self):
        r = parse_approval("OR-SAG-001 看起来不错", "vp")
        self.assertFalse(r["ok"])
        self.assertIn("no verdict token", r["reason"])

    def test_no_id_rejected(self):
        r = parse_approval("Go", "vp")
        self.assertFalse(r["ok"])
        self.assertIn("no requirement id", r["reason"])

    def test_empty_rejected(self):
        self.assertFalse(parse_approval("", "vp")["ok"])
        self.assertFalse(parse_approval(None, "vp")["ok"])

    def test_no_actor_rejected(self):
        r = parse_approval("批复 OR-SAG-001 Go", "")
        self.assertFalse(r["ok"])
        self.assertIn("missing actor", r["reason"])

    def test_determinism(self):
        import json
        outs = {json.dumps(parse_approval("【总裁令·批复 OR-SAG-002 Go】", "vp"), sort_keys=True)
                for _ in range(5)}
        self.assertEqual(len(outs), 1)


if __name__ == "__main__":
    unittest.main()
