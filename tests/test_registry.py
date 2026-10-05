#!/usr/bin/env python3
"""Artifact 注册与执行门禁测试。"""
import importlib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "engine"))
reg_mod = importlib.import_module("registry")


class TestRegistrationGate(unittest.TestCase):
    def test_self_verification_rejected(self):
        reg = {"artifacts": [], "events": []}
        r = reg_mod.register(reg, {
            "id": "rt-x", "pattern": "≤N 条", "program": "/tmp/x.py",
            "tests": ["t1"], "status": "verified",
            "source": "ag-a", "verified_by": "ag-a",
        })
        self.assertFalse(r["ok"])
        self.assertIn("self-verification not allowed", r["reason"])

    def test_unverified_rejected(self):
        reg = {"artifacts": [], "events": []}
        r = reg_mod.register(reg, {
            "id": "rt-y", "pattern": "≤N 条", "program": "/tmp/y.py",
            "tests": ["t1"], "status": "candidate", "source": "ag-a", "verified_by": "qa-ag",
        })
        self.assertFalse(r["ok"])
        self.assertIn("status must be verified", r["reason"])

    def test_missing_tests_rejected(self):
        reg = {"artifacts": [], "events": []}
        r = reg_mod.register(reg, {
            "id": "rt-z", "program": "/tmp/z.py", "status": "verified",
            "source": "ag-a", "verified_by": "qa-ag",
        })
        self.assertFalse(r["ok"])
        self.assertIn("missing tests", r["reason"])

    def test_valid_registration(self):
        reg = {"artifacts": [], "events": []}
        r = reg_mod.register(reg, {
            "id": "rt-ok", "pattern": "≤N 条", "program": "/tmp/ok.py",
            "tests": ["t1"], "status": "verified", "source": "ag-a", "verified_by": "qa-ag",
        })
        self.assertTrue(r["ok"])
        self.assertEqual(len(reg["artifacts"]), 1)


class TestRunGate(unittest.TestCase):
    def test_unverified_artifact_not_loaded(self):
        reg = {"artifacts": [{"id": "rt-1", "status": "candidate", "program": "/tmp/1.py"}], "events": []}
        r = reg_mod.run(reg, "rt-1", {})
        self.assertFalse(r["ok"])
        self.assertIn("not verified", r["reason"])

    def test_verified_artifact_runs(self):
        art = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "src", "engine", "artifacts", "rt-001-item-count.py")
        reg = {"artifacts": [{"id": "rt-001", "status": "verified", "program": art}], "events": []}
        r = reg_mod.run(reg, "rt-001", {"text": "- a\n- b\n- c", "max_items": 3})
        self.assertTrue(r["ok"])
        out = __import__("json").loads(r["stdout"])
        self.assertEqual(out, {"pass": True, "count": 3})

    def test_determinism_of_artifact(self):
        art = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "src", "engine", "artifacts", "rt-001-item-count.py")
        reg = {"artifacts": [{"id": "rt-001", "status": "verified", "program": art}], "events": []}
        outs = {reg_mod.run(reg, "rt-001", {"text": "- a\n- b\n- c\n- d", "max_items": 3})["stdout"] for _ in range(3)}
        self.assertEqual(len(outs), 1)


if __name__ == "__main__":
    unittest.main()
