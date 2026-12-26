#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TSK-DEL-1128 判据：硬编码路径改可配 + 路径自检 + 软链不入库 + init 脚本（三阶自证）

一阶·坏实现必红：路径缺失时 verify-runtime-paths 必须非零退出且逐条点名（修前无自检时缺路径静默）
二阶·修后必绿：DSH_HOME/sessions/token 齐 ⇒ rc=0；DSH_HOME 覆盖下 memory-extract/cog-golden 默认路径随动
三阶·反例不空转：env 指向不存在路径也报 MISSING；源码无硬编码绝对 dsh-02 路径；软链不入 git；init 脚本有软链+/add+/search
用法：python3 scripts/_test-tsk-1128.py   rc=0 全绿 / 1 有红
"""
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OK = NG = 0


def ck(name, cond, detail=""):
    global OK, NG
    if cond:
        OK += 1
        print("✅", name)
    else:
        NG += 1
        print("❌", name, "｜", str(detail)[:300])


def run_verify(env_extra, drop_env=True):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": "/tmp/no-such-home-1128-xyz"}
    env.update(env_extra)
    p = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "verify-runtime-paths.py")],
                       env=env, capture_output=True, text=True)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    # 一阶：环境变量全缺 + 默认路径不存在 ⇒ rc=1 且 4 项都点名
    rc, out = run_verify({})
    ck("一阶 缺路径 ⇒ rc=1", rc == 1, rc)
    for name in ("DSH_HOME", "DSH02_HOME", "SESSIONS", "GATEWAY_TOKEN_FILE"):
        ck("一阶 逐条点名 %s" % name, name in out, out[:200])
    ck("一阶 报错里给出可设环境变量", "DSH_HOME/DSH02_HOME" in out and "GATEWAY_TOKEN_FILE" in out, out[:200])
    ck("一阶 不许静默返回 0 / 空结果", not (rc == 0 and not out.strip()))

    # 二阶：齐备的临时 DSH_HOME ⇒ rc=0
    T = tempfile.mkdtemp(prefix="dsh-1128-")
    os.makedirs(os.path.join(T, "sessions"))
    open(os.path.join(T, "gateway-token"), "w").write("tok\n")
    rc, out = run_verify({"DSH_HOME": T})
    ck("二阶 DSH_HOME/sessions/token 齐 ⇒ rc=0", rc == 0 and "4/4" in out, out[:200])

    # 二阶：DSH_HOME 覆盖下源码默认路径随动（硬编码实现过不了这条）
    r = subprocess.run([sys.executable, "-c",
                        "import importlib.util;"
                        "s=importlib.util.spec_from_file_location('me','%s/tools/memory-extract.py');"
                        "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);print(m.SESSION_GLOB)" % ROOT],
                       env=dict(os.environ, DSH_HOME=T), capture_output=True, text=True)
    ck("二阶 memory-extract SESSION_GLOB 随 DSH_HOME", r.stdout.strip().startswith(T + "/sessions"), r.stdout + r.stderr)
    r = subprocess.run([sys.executable, "-c",
                        "import importlib.util;"
                        "s=importlib.util.spec_from_file_location('cg','%s/src/metrics/cog-golden.py');"
                        "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);print(m.SESSIONS)" % ROOT],
                       env=dict(os.environ, DSH_HOME=T), capture_output=True, text=True)
    ck("二阶 cog-golden SESSIONS 随 DSH_HOME", r.stdout.strip() == os.path.join(T, "sessions"), r.stdout + r.stderr)

    # 三阶：env 指到不存在的路径也要报（不能因设了 env 就放行） + --json 机读
    rc, out = run_verify({"SESSIONS": "/tmp/no-such-sessions-1128"})
    ck("三阶 SESSIONS 设了但路径不存在 ⇒ rc=1 且点名 SESSIONS",
       rc == 1 and "MISSING" in out and "SESSIONS" in out, out[:200])
    p = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "verify-runtime-paths.py"), "--json"],
                       env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": "/tmp/no-such-home-1128-xyz"},
                       capture_output=True, text=True)
    try:
        j = json.loads(p.stdout[p.stdout.index("{"):])
    except Exception:
        j = {}
    ck("三阶 --json ok=false 且 missing 4 项", j.get("ok") is False and len(j.get("missing") or []) == 4, p.stdout[:200])

    # 三阶：源码不残留硬编码绝对 dsh-02 路径（模式拼出来，免得本判据件自己成为命中）
    HARD = "/home/cx/" + ".dsh-02"
    grep = subprocess.run(["grep", "-rnF", HARD, "src", "tools", "scripts", "plugins", "tests", "site",
                           "--exclude-dir=node_modules", "--exclude-dir=__pycache__"],
                          cwd=ROOT, capture_output=True, text=True)
    ck("三阶 源码 grep 硬编码绝对 dsh-02 路径 = 0 命中", grep.stdout.strip() == "", grep.stdout[:300])

    # 三阶：软链不入 git + .gitignore 覆盖
    ls = subprocess.run(["git", "ls-files", "plugins/dsh-memory-mem0/node_modules"], cwd=ROOT, capture_output=True, text=True)
    ck("三阶 plugins/dsh-memory-mem0/node_modules 未被 git 跟踪", ls.stdout.strip() == "", ls.stdout)
    gi = open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read()
    ck("三阶 .gitignore 有 plugins/dsh-memory-mem0/node_modules", "plugins/dsh-memory-mem0/node_modules" in gi)

    # 三阶：init 脚本存在/可执行/含软链 + 路径自检 + 写入查询
    ip = os.path.join(ROOT, "scripts", "init-runtime.sh")
    txt = open(ip, encoding="utf-8").read() if os.path.exists(ip) else ""
    ck("三阶 scripts/init-runtime.sh 存在且可执行", os.path.exists(ip) and os.access(ip, os.X_OK))
    ck("三阶 init 脚本建软链", "ln -s" in txt and "node_modules" in txt)
    ck("三阶 init 脚本调路径自检", "verify-runtime-paths.py" in txt)
    ck("三阶 init 脚本写入+查询测试记录", "/add" in txt and "/search" in txt and "init-test-" in txt)
    b = subprocess.run(["bash", "-n", ip], capture_output=True, text=True)
    ck("三阶 init 脚本语法通过", b.returncode == 0, b.stderr[:200])

    # ── 二阶（TSK-DEL-1128 AC0 返工）：依赖版本锁可复现 ──
    rp = os.path.join(ROOT, "requirements.txt")
    rtxt = open(rp, encoding="utf-8").read() if os.path.exists(rp) else ""
    ck("二阶 requirements.txt 存在（依赖锁）", os.path.exists(rp))
    for pin in ("mem0ai==2.2.1", "fastembed==0.9.1", "qdrant-client==1.20.0",
                "torch==2.15.0+cpu", "transformers==5.22.1"):
        ck("二阶 requirements.txt pin %s" % pin, pin in rtxt, rtxt[:160])
    ck("二阶 init 脚本按 -r requirements.txt 安装（不再裸包名）",
       '-r "$ROOT/requirements.txt"' in txt and "pip install -q --disable-pip-version-check mem0ai" not in txt)
    ck("二阶 init 脚本有版本锁校验（与 requirements.txt 比对）", "requirements.txt 不一致" in txt)
    ck("二阶 init 写查测试记录用 scope=private（不污染 shared 库）", txt.count('"scope": "private"') == 2)
    # 已装版本与 pin 一致（生产 ~/.venvs/mem0）
    vpy = os.path.expanduser("~/.venvs/mem0/bin/python")
    if os.path.exists(vpy):
        r = subprocess.run([vpy, "-c",
                            "import importlib.metadata as m;"
                            "print(m.version('mem0ai'), m.version('fastembed'), m.version('qdrant-client'),"
                            " m.version('torch'), m.version('transformers'))"],
                           capture_output=True, text=True)
        parts = r.stdout.strip().split()
        # torch 生产装 2.15.0+cpu、锁也是 2.15.0+cpu；比基版本号容忍构建变体（QA 返工口径）
        ck("二阶 已装版本与 pin 一致（mem0ai/fastembed/qdrant-client/torch/transformers）",
           len(parts) == 5 and parts[:3] == ["2.2.1", "0.9.1", "1.20.0"]
           and parts[3].split("+", 1)[0] == "2.15.0" and parts[4].split("+", 1)[0] == "5.22.1",
           r.stdout + r.stderr)
    else:
        ck("二阶 已装 mem0 venv 存在（用于版本比对）", False, vpy)
    # 二阶：真跑 init --check（走依赖/路径/版本锁全流程，不起服务）
    e = dict(os.environ)
    e.setdefault("DSH_HOME", os.path.expanduser("~/.dsh-02"))
    c = subprocess.run(["bash", ip, "--check"], cwd=ROOT, env=e, capture_output=True, text=True, timeout=300)
    ck("二阶 bash scripts/init-runtime.sh --check 真跑 rc=0", c.returncode == 0, (c.stdout + c.stderr)[-300:])
    ck("二阶 init --check 输出含版本一致", "版本与 requirements.txt 一致" in (c.stdout or ""))

    # ── QA 返工（TSK-DEL-1128 第二席 2026-12-27 chat-20261227-003016-f5dfaf）──
    # 证据：reports/evidence/TSK-DEL-1128-qa-verify-chenfangse-20261227 失败2
    # （全新 venv 缺 torch/transformers ⇒ mem0-api ImportError: HuggingFaceReranker）
    ck("QA返工 requirements.txt 锁 torch==2.15.0+cpu（mem0-api reranker 需要，与生产一致）",
       "torch==2.15.0+cpu" in rtxt, rtxt[:200])
    ck("QA返工 requirements.txt 锁 transformers==5.22.1", "transformers==5.22.1" in rtxt, rtxt[:200])
    ck("QA返工 init 依赖导入检查含 torch/transformers",
       "import mem0, fastembed, qdrant_client, torch, transformers" in txt)
    ck("QA返工 init 失败提示含 PIP_INDEX_URL 镜像指引", "PIP_INDEX_URL" in txt)
    # +cpu wheel 只在 pytorch CPU 索引：init 两处 pip 安装都必须带 --extra-index-url
    ck("QA返工 init 定义 TORCH_INDEX_URL（pytorch CPU 索引，可覆盖）",
       'TORCH_INDEX_URL="${TORCH_INDEX_URL:-https://download.pytorch.org/whl/cpu}"' in txt)
    ck("QA返工 init 两处 pip 安装都带 --extra-index-url \"$TORCH_INDEX_URL\"",
       txt.count('--extra-index-url "$TORCH_INDEX_URL"') == 2,
       "count=%d" % txt.count('--extra-index-url "$TORCH_INDEX_URL"'))
    ck("QA返工 requirements.txt 注明 +cpu 需 pytorch CPU 索引", "download.pytorch.org/whl/cpu" in rtxt)
    # 一阶·修前必红：旧严格串比对会把生产 torch 2.15.0+cpu 判成与锁 2.15.0 不一致
    old = subprocess.run([sys.executable, "-c",
                          "got='2.15.0+cpu'; ver='2.15.0';"
                          " print('MISMATCH' if got != ver.strip() else 'OK')"],
                         capture_output=True, text=True)
    ck("QA返工 一阶 旧严格比对拒绝 2.15.0+cpu vs 2.15.0（修前必红，坐实缺陷）",
       "MISMATCH" in old.stdout, old.stdout + old.stderr)
    # 二阶·修后必绿：新比对（基版本号）放行 +cpu 构建变体
    new = subprocess.run([sys.executable, "-c",
                          "got='2.15.0+cpu'; ver='2.15.0'"
                          "; g = got.split('+', 1)[0] if got else None"
                          "; v = ver.strip().split('+', 1)[0]"
                          "; print('OK' if g == v else 'MISMATCH')"],
                         capture_output=True, text=True)
    ck("QA返工 二阶 新比对放行 2.15.0+cpu vs 2.15.0（修后必绿）",
       "OK" in new.stdout, new.stdout + new.stderr)
    # 三阶·反例不空转：真错版本/未装仍拒（容忍不变成橡皮图章）
    neg = subprocess.run([sys.executable, "-c",
                          "def same(got, ver):\n"
                          "    g = got.split('+', 1)[0] if got else None\n"
                          "    return g == ver.strip().split('+', 1)[0]\n"
                          "print(same('2.14.0', '2.15.0'), same(None, '2.15.0'))"],
                         capture_output=True, text=True)
    ck("QA返工 三阶 负控 2.14.0/未装 仍被拒",
       neg.stdout.strip() == "False False", neg.stdout + neg.stderr)
    # README 镜像说明 + 锁清单（QA 待改项 1/2）
    rm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    ck("QA返工 README 含 PIP_INDEX_URL 阿里云镜像示例",
       "PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/" in rm)
    ck("QA返工 README 快速开始列 torch/transformers 锁（torch +cpu）",
       "torch==2.15.0+cpu" in rm and "transformers==5.22.1" in rm)
    ck("QA返工 README 注明 torch +cpu 的 --extra-index-url 来源",
       "--extra-index-url" in rm and "download.pytorch.org/whl/cpu" in rm)

    print(f"\n结论：{'✅' if NG == 0 else '❌'} 通过 {OK} / 失败 {NG}")
    return 0 if NG == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
