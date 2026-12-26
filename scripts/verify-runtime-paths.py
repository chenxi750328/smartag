#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify-runtime-paths.py — 运行时路径自检（TSK-DEL-1128 AC2）

逐条解析运行时路径（可被环境变量覆盖），存在性不通过就**逐条**指出来（缺哪个路径 +
对应该设的环境变量），非零退出；不静默降级、不返回空结果当通过。

⚠ 与 scripts/verify-runtime-schema.py 不同：那个是 runtime-invoke-v1 的 schema 结构校验，
   与 DSH 路径毫无关系（TSK-DEL-1122 原 AC 误指过它）。

用法：
  python3 scripts/verify-runtime-paths.py          # 人读
  python3 scripts/verify-runtime-paths.py --json   # 机读
退出码：0=全部路径存在；1=有缺失；2=用法错。
"""
import argparse
import json
import os
import sys


def _home_from_env():
    return os.environ.get("DSH02_HOME") or os.environ.get("DSH_HOME")


def resolve():
    """返回 [(name, path, env_var, kind, source)]；kind ∈ dir|file。

    source: env = 来自环境变量；default = 用默认值（需环境变量才能改）。
    """
    rows = []
    dsh_home_env = _home_from_env()
    dsh_home = dsh_home_env or os.path.expanduser("~/.dsh-02")
    rows.append(("DSH_HOME", dsh_home, "DSH_HOME/DSH02_HOME", "dir",
                 "env" if dsh_home_env else "default"))
    rows.append(("DSH02_HOME", dsh_home, "DSH02_HOME/DSH_HOME", "dir",
                 "env" if dsh_home_env else "default"))
    sess = os.environ.get("SESSIONS") or os.path.join(dsh_home, "sessions")
    rows.append(("SESSIONS", sess, "SESSIONS", "dir", "env" if os.environ.get("SESSIONS") else "default"))
    tok = os.environ.get("GATEWAY_TOKEN_FILE") or os.path.join(dsh_home, "gateway-token")
    rows.append(("GATEWAY_TOKEN_FILE", tok, "GATEWAY_TOKEN_FILE", "file",
                 "env" if os.environ.get("GATEWAY_TOKEN_FILE") else "default"))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="SmartAG 运行时路径自检（非 schema 校验）")
    ap.add_argument("--json", action="store_true", help="机读输出")
    a = ap.parse_args(argv)

    rows = resolve()
    missing, results = [], []
    for name, path, env_var, kind, source in rows:
        ok = os.path.isdir(path) if kind == "dir" else os.path.isfile(path)
        results.append({"name": name, "path": path, "env": env_var, "kind": kind,
                        "source": source, "ok": ok})
        if not ok:
            missing.append({"name": name, "path": path, "env": env_var, "kind": kind, "source": source})

    if a.json:
        print(json.dumps({"ok": not missing, "missing": missing, "results": results},
                         ensure_ascii=False, indent=1))
    else:
        for r in results:
            if r["ok"]:
                print("OK   %-20s %s (%s)" % (r["name"], r["path"], "env" if r["source"] == "env" else "默认"))
            else:
                print("MISSING %-17s %s —— 设置环境变量 %s 指向实际路径（当前来源=%s）"
                      % (r["name"], r["path"], r["env"], "环境变量" if r["source"] == "env" else "默认值"))
        print("路径自检：%d/%d 通过%s" % (len(rows) - len(missing), len(rows),
                                        "；缺 %d 项" % len(missing) if missing else ""))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
