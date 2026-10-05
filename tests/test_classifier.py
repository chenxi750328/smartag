#!/usr/bin/env python3
"""
SmartAG 测试（无外部依赖，标准库 unittest）

运行：
  python3 -m unittest discover -s tests -v
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src", "gateway"))
sys.path.insert(0, os.path.join(ROOT, "src", "metrics"))

import gateway  # noqa: E402
import importlib
cal = importlib.import_module("cog-calibrate")  # 模块名含连字符，需 importlib  # noqa: E402


class TestContextStrip(unittest.TestCase):
    def test_removes_system_reminder(self):
        text = "<system-reminder>You are teammate X</system-reminder>\n真正任务：跑探针"
        out = gateway.strip_context(text)
        self.assertNotIn("system-reminder", out)
        self.assertIn("真正任务", out)

    def test_removes_runtime_context(self):
        text = "Current runtime context. This snapshot supersedes earlier.\n\n任务：写测试"
        out = gateway.strip_context(text)
        self.assertNotIn("Current runtime context", out)
        self.assertIn("任务：写测试", out)

    def test_noop_on_plain_text(self):
        self.assertEqual(gateway.strip_context("跑一下健康探针"), "跑一下健康探针")


class TestHeuristicTier(unittest.TestCase):
    def test_trivial(self):
        r = gateway.heuristic_tier("跑一下健康探针并报数字")
        self.assertEqual(r["tier"], "trivial")
        self.assertFalse(r["ambiguous"])

    def test_long_is_complex(self):
        r = gateway.heuristic_tier("x" * 1300)
        self.assertEqual(r["tier"], "complex")

    def test_code_plus_design_is_complex(self):
        r = gateway.heuristic_tier("重构这段代码 ```python\ndef f(): pass``` 涉及跨模块架构")
        self.assertEqual(r["tier"], "complex")

    def test_short_without_verbs_is_trivial(self):
        # 已知局限：这类「多步但边界清晰」的任务会被判 trivial。
        # 这正是经验校准要解决的问题——分档不能靠文本推断。
        r = gateway.heuristic_tier("把三个文件里的重复函数合并并更新测试，然后跑一遍回归")
        self.assertEqual(r["tier"], "trivial")
        self.assertFalse(r["ambiguous"])

    def test_chinese_design_verbs_match(self):
        # 回归测试：JS/Python 的 \b 是 ASCII 边界，中文关键词不能包在 \b(...) 里
        for verb in ("设计", "架构", "重构", "根因", "评审", "跨模块"):
            self.assertTrue(gateway.DESIGN_VERBS.search(verb), f"{verb} 应匹配")

    def test_english_verbs_match(self):
        self.assertTrue(gateway.DESIGN_VERBS.search("refactor the module"))
        self.assertFalse(gateway.DESIGN_VERBS.search("just run the probe"))


class TestWoExtraction(unittest.TestCase):
    def test_rcog(self):
        m = gateway.WO_RE.search("请为 R-COG-19 设计接口冻结方案")
        self.assertIsNotNone(m)
        self.assertEqual(m.group(0), "R-COG-19")

    def test_wo_kind(self):
        m = gateway.WO_RE.search("执行 WO-DEV-NEURO-F7-PERF 的验收")
        self.assertIsNotNone(m)

    def test_smartag_own_wo(self):
        m = gateway.WO_RE.search("为 R-SAG-01 实现 artifact 执行门禁")
        self.assertIsNotNone(m)
        self.assertEqual(m.group(0), "R-SAG-01")

    def test_no_wo(self):
        self.assertIsNone(gateway.WO_RE.search("跑一下探针"))


class TestTierRouting(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(gateway.TIER_ROUTE["trivial"], "local-flash-next")
        self.assertEqual(gateway.TIER_ROUTE["standard"], "deepseek-flash")
        self.assertEqual(gateway.TIER_ROUTE["complex"], "deepseek-pro")


class TestConstraints(unittest.TestCase):
    def test_char_limit(self):
        rules = cal.constraints("用 ≤40 字说明 TR1 门禁")
        self.assertIn("chars<=40", [r[0] for r in rules])

    def test_item_limit(self):
        rules = cal.constraints("输出缺失项清单（≤3 条）")
        self.assertIn("items<=3", [r[0] for r in rules])

    def test_pass_nogo(self):
        rules = cal.constraints("输出 PASS 或 NO-GO")
        self.assertIn("must_contain_pass_or_nogo", [r[0] for r in rules])

    def test_no_constraints(self):
        self.assertEqual(cal.constraints("随便写一段分析"), [])

    def test_count_items_bullets(self):
        text = "- a\n- b\n- c\n说明段落"
        self.assertEqual(cal.count_items(text), 3)

    def test_count_items_fallback_lines(self):
        text = "第一行\n第二行"
        self.assertEqual(cal.count_items(text), 2)

    def test_evaluate_item_pass(self):
        out = {"out": "- 缺 A\n- 缺 B\n- 缺 C"}
        r = cal.evaluate("输出缺失项（≤3 条）", out)
        self.assertTrue(r["measurable"])
        self.assertTrue(r["passed"])

    def test_evaluate_item_fail(self):
        out = {"out": "- a\n- b\n- c\n- d\n- e"}
        r = cal.evaluate("输出缺失项（≤3 条）", out)
        self.assertFalse(r["passed"])


class TestFailClosedRouting(unittest.TestCase):
    """INV-5：未知路由默认拒，不静默回退。"""

    def test_known_model_resolves(self):
        self.assertEqual(gateway.resolve_route("deepseek-v4-pro"), "deepseek-pro")
        self.assertEqual(gateway.resolve_route("vc-auto"), "vc-auto")

    def test_unknown_model_is_rejected(self):
        self.assertIsNone(gateway.resolve_route("gpt-99"))
        self.assertIsNone(gateway.resolve_route(""))

    def test_alias_resolution(self):
        self.assertEqual(gateway.resolve_route("auto"), "vc-auto")
        self.assertEqual(gateway.resolve_route("qwen3.8:27b-96k"), "local-27b")


if __name__ == "__main__":
    unittest.main()
