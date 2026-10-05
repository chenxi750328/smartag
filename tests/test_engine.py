#!/usr/bin/env python3
"""确定性验证引擎测试。

核心断言不是「结论正确」，而是「同一输入恒等结论」——这是确定性路径的定义。
"""
import importlib
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "engine"))
ver = importlib.import_module("verifier")


class TestDeterminism(unittest.TestCase):
    def test_same_input_same_output(self):
        task = "输出缺失项清单（≤3 条），并给出 PASS 或 NO-GO"
        out = "- 缺 A\n- 缺 B\n- 缺 C\n结论：NO-GO"
        a = ver.verify(task, out)
        b = ver.verify(task, out)
        self.assertEqual(a, b)

    def test_no_randomness_across_runs(self):
        task = "用 ≤40 字说明 TR1 门禁"
        out = "TR1 验证概念可行性，防控早期风险。"
        results = {str(ver.verify(task, out)) for _ in range(5)}
        self.assertEqual(len(results), 1)


class TestCriteriaParsing(unittest.TestCase):
    def test_ge_is_supported(self):
        rules = ver.parse_criteria("关键 NFR 约束 ≥3 条")
        self.assertTrue(any(r["type"] == "items" and r["op"] == ">=" for r in rules))

    def test_le_chars(self):
        rules = ver.parse_criteria("用 ≤40 字说明")
        self.assertTrue(any(r["type"] == "chars" and r["op"] == "<=" and r["n"] == 40 for r in rules))

    def test_json_only_when_required(self):
        # 任务里提到 JSON 文件名，不等于要求 JSON 输出
        self.assertFalse(any(r["type"] == "contains_json" for r in ver.parse_criteria("读取 data/ag.json 并总结")))
        self.assertTrue(any(r["type"] == "contains_json" for r in ver.parse_criteria("以 JSON 格式输出")))

    def test_tool_tasks_are_inconclusive(self):
        rules = ver.parse_criteria("只读侦察，不要修改任何文件，用 read/grep 工具")
        self.assertTrue(any(r["type"] == "requires_tools" for r in rules))


class TestDeliverable(unittest.TestCase):
    def test_answer_marker(self):
        text = "我们需要回答中文。需要简洁。句子：CDCP 授权访问，TR1 验证可行性，PDCP 确认成果。"
        d, layer = ver.deliverable(text)
        self.assertEqual(layer, "answer-marker")
        self.assertIn("CDCP", d)

    def test_tool_call_returns_empty(self):
        d, layer = ver.deliverable("TOOL call: read file")
        self.assertEqual(layer, "tool-call")
        self.assertEqual(d, "")

    def test_empty(self):
        self.assertEqual(ver.deliverable("")[1], "empty")


class TestVerdict(unittest.TestCase):
    def test_item_count_pass(self):
        v = ver.verify("输出缺失项（≤3 条）", "- a\n- b\n- c")
        self.assertEqual(v["verdict"], "pass")

    def test_item_count_fail(self):
        v = ver.verify("输出缺失项（≤3 条）", "- a\n- b\n- c\n- d\n- e")
        self.assertEqual(v["verdict"], "fail")

    def test_minimum_items(self):
        v = ver.verify("列出关键约束 ≥3 条", "- a\n- b\n- c")
        self.assertEqual(v["verdict"], "pass")

    def test_no_criteria_is_inconclusive_not_fail(self):
        v = ver.verify("随便写一段分析", "任何文本")
        self.assertEqual(v["verdict"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
