#!/usr/bin/env python3
"""Artifact 注册与执行门禁测试（对齐 vcompany INV-4 / INV-5）。"""
import importlib
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "engine"))
reg_mod = importlib.import_module("registry")

ART = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "src", "engine", "artifacts", "rt-001-item-count.py")


class TestRegistrationGate(unittest.TestCase):
    def test_self_approval_rejected(self):
        reg = {"artifacts": [], "events": []}
        r = reg_mod.register(reg, {"id": "rt-x", "program": ART, "tests": ["t1"],
                                   "status": "active", "source": "ag-a", "approvedBy": "ag-a"})
        self.assertFalse(r["ok"])
        self.assertIn("self-approval not allowed (INV-4)", r["reason"])

    def test_new_artifact_cannot_be_active_without_approver(self):
        reg = {"artifacts": [], "events": []}
        r = reg_mod.register(reg, {"id": "rt-y", "program": ART, "tests": ["t1"],
                                   "status": "active", "source": "ag-a"})
        self.assertFalse(r["ok"])
        self.assertIn("active requires approvedBy", r["reason"])

    def test_shadow_registration_ok(self):
        reg = {"artifacts": [], "events": []}
        r = reg_mod.register(reg, {"id": "rt-z", "program": ART, "tests": ["t1"],
                                   "status": "shadow", "source": "ag-a"})
        self.assertTrue(r["ok"])

    def test_missing_tests_rejected(self):
        reg = {"artifacts": [], "events": []}
        r = reg_mod.register(reg, {"id": "rt-w", "program": ART, "status": "shadow", "source": "ag-a"})
        self.assertFalse(r["ok"])
        self.assertIn("missing tests", r["reason"])

    def test_unknown_status_rejected(self):
        reg = {"artifacts": [], "events": []}
        r = reg_mod.register(reg, {"id": "rt-v", "program": ART, "tests": ["t1"],
                                   "status": "verified", "source": "ag-a"})
        self.assertFalse(r["ok"])
        self.assertIn("status must be shadow or active", r["reason"])


class TestApplyGate(unittest.TestCase):
    def test_shadow_to_active_needs_external_approver(self):
        reg = {"artifacts": [{"id": "rt-1", "status": "shadow", "program": ART,
                             "tests": ["t1"], "source": "ag-a"}], "events": []}
        r = reg_mod.apply(reg, "rt-1", "ag-a")
        self.assertFalse(r["ok"])
        self.assertIn("self-approval", r["reason"])
        r2 = reg_mod.apply(reg, "rt-1", "vp")
        self.assertTrue(r2["ok"])
        self.assertEqual(reg["artifacts"][0]["status"], "active")

    def test_shadow_cannot_run(self):
        reg = {"artifacts": [{"id": "rt-1", "status": "shadow", "program": ART}], "events": []}
        r = reg_mod.run(reg, "rt-1", {})
        self.assertFalse(r["ok"])
        self.assertIn("not active", r["reason"])


class TestRunGate(unittest.TestCase):
    def test_active_artifact_runs(self):
        reg = {"artifacts": [{"id": "rt-001", "status": "active", "program": ART,
                             "source": "ag-a", "approvedBy": "vp"}], "events": []}
        r = reg_mod.run(reg, "rt-001", {"text": "- a\n- b\n- c", "max_items": 3})
        self.assertTrue(r["ok"])
        self.assertEqual(json.loads(r["stdout"]), {"pass": True, "count": 3})

    def test_determinism_of_artifact(self):
        reg = {"artifacts": [{"id": "rt-001", "status": "active", "program": ART}], "events": []}
        outs = {reg_mod.run(reg, "rt-001", {"text": "- a\n- b\n- c\n- d", "max_items": 3})["stdout"]
                for _ in range(3)}
        self.assertEqual(len(outs), 1)


if __name__ == "__main__":
    unittest.main()
