#!/usr/bin/env python3
"""rt-001：确定性程序 — 检查「输出 ≤N 条」约束。

输入: {"text": "...", "max_items": 3}
输出: {"pass": bool, "count": int}
"""
import json
import re
import sys


def main():
    payload = json.loads(sys.argv[1])
    text = payload.get("text", "")
    n = int(payload.get("max_items", 3))
    bullets = [l for l in text.split("\n") if re.match(r"^\s*([-*]|\d+\.|[a-z]\))\s+\S", l)]
    count = len(bullets) if bullets else len([l for l in text.split("\n") if l.strip()])
    print(json.dumps({"pass": count <= n, "count": count}))


if __name__ == "__main__":
    main()
