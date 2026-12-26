#!/usr/bin/env bash
# SmartAG 干净 clone 初始化脚本（TSK-DEL-1128 AC1）
#
# 目标：新 clone（工作机无 ~/.dsh-02、DB 为空）按 README 跑本脚本即可起服务并写入/查询
# 一条测试记录；依赖安装由本脚本负责（plugins/dsh-memory-mem0/node_modules 软链不入库）。
#
# 用法：
#   bash scripts/init-runtime.sh            # 初始化 + 起 mem0-api + 写/查一条测试记录
#   bash scripts/init-runtime.sh --check    # 只查依赖/路径，不起服务
# 可用环境变量：DSH_HOME（缺省 ~/.dsh-02）、MEM0_API_PORT（缺省 8766）、
#              SMARTAG_PYTHON（缺省 自动：~/.venvs/mem0/bin/python 或 python3）
#
# 退出码：0=服务就绪且写入/查询通过；1=依赖缺失或服务/写入/查询失败。
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

DSH_HOME="${DSH_HOME:-$HOME/.dsh-02}"
PORT="${MEM0_API_PORT:-8766}"
BASE="http://127.0.0.1:${PORT}"
CHECK_ONLY=0
[ "${1:-}" = "--check" ] && CHECK_ONLY=1

say() { echo "[init] $*"; }
fail() { echo "[init] ✗ $*" >&2; exit 1; }

# ── ① node_modules 软链（不入库；.gitignore 已忽略，git rm --cached 已摘除）──
NM="$ROOT/plugins/dsh-memory-mem0/node_modules"
if [ ! -e "$NM" ]; then
  TGT="$DSH_HOME/profiles/web/node_modules"
  mkdir -p "$TGT"
  ln -s "$TGT" "$NM"
  say "node_modules 软链已建：$NM -> $TGT"
else
  say "node_modules 已存在：$NM"
fi

# ── ② DSH_HOME / sessions / gateway token（干净机器上可能全无，这里建起来）──
mkdir -p "$DSH_HOME/sessions"
if [ ! -f "$DSH_HOME/gateway-token" ]; then
  python3 -c "import secrets;print(secrets.token_urlsafe(24))" > "$DSH_HOME/gateway-token"
  chmod 600 "$DSH_HOME/gateway-token" 2>/dev/null || true
  say "已生成 gateway token：$DSH_HOME/gateway-token"
fi

# ── ③ 依赖命令检查（python3/node/zstd）──
for c in python3 node zstd; do
  command -v "$c" >/dev/null 2>&1 || fail "缺依赖命令：$c（请先安装）"
done
say "依赖命令齐：python3/node/zstd"

# ── ④ 路径自检（verify-runtime-paths.py；缺路径逐条报错而非静默）──
if ! python3 "$ROOT/scripts/verify-runtime-paths.py"; then
  fail "路径自检未过（见上）；如路径不在默认位置，请设 DSH_HOME/SESSIONS/GATEWAY_TOKEN_FILE 后重跑"
fi

# ── ⑤ mem0 运行依赖（venv：~/.venvs/mem0 或 SMARTAG_PYTHON）──
PY="${SMARTAG_PYTHON:-}"
if [ -z "$PY" ]; then
  if [ -x "$HOME/.venvs/mem0/bin/python" ]; then
    PY="$HOME/.venvs/mem0/bin/python"
  else
    PY="$ROOT/.venv-mem0/bin/python"
  fi
fi
# TSK-DEL-1128 QA 返工（2026-12-27）：torch 锁 +cpu 本地版本（与生产一致），wheel 只在
# pytorch 官方 CPU 索引；plain torch 2.15.0 会连带 15 个 nvidia-* CUDA 包（数 GB 死重，
# reranker 只用 CPU，不取）。本机实测 download.pytorch.org 可达 12MB/s；可 TORCH_INDEX_URL 覆盖。
TORCH_INDEX_URL="${TORCH_INDEX_URL:-https://download.pytorch.org/whl/cpu}"
if [ ! -x "$PY" ]; then
  say "未发现 mem0 venv，创建 $ROOT/.venv-mem0 并按 requirements.txt 安装依赖（版本已锁）"
  python3 -m venv "$ROOT/.venv-mem0" || fail "venv 创建失败"
  "$ROOT/.venv-mem0/bin/pip" install -q --disable-pip-version-check \
    --extra-index-url "$TORCH_INDEX_URL" -r "$ROOT/requirements.txt" \
    || fail "pip 安装依赖失败（pip install -r requirements.txt；torch +cpu 需 pytorch CPU 索引，init 已自动带 --extra-index-url）"
  PY="$ROOT/.venv-mem0/bin/python"
fi
if ! "$PY" -c "import mem0, fastembed, qdrant_client, torch, transformers" >/dev/null 2>&1; then
  say "mem0 依赖不全，按 requirements.txt 安装（版本已锁）"
  # QA 2026-12-27 实测：本机 pypi.org 不可达时先 export PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/ 再重跑
  "$PY" -m pip install -q --disable-pip-version-check \
    --extra-index-url "$TORCH_INDEX_URL" -r "$ROOT/requirements.txt" \
    || fail "pip 安装依赖失败（pip install -r requirements.txt；国内网络可设 PIP_INDEX_URL 镜像后重跑）"
fi
# TSK-DEL-1128 AC0：版本锁校验 —— 已装版本必须与 requirements.txt 的 pin 一致
if ! "$PY" - "$ROOT/requirements.txt" <<'PYCHK'
import sys, importlib.metadata as md
bad = []
for line in open(sys.argv[1], encoding="utf-8"):
    line = line.split("#", 1)[0].strip()
    if not line or "==" not in line:
        continue
    name, ver = line.split("==", 1)
    try:
        got = md.version(name.strip())
    except Exception:
        got = None
    # TSK-DEL-1128 QA 返工（2026-12-27）：版本锁比对基版本号，容忍 +本地标签构建变体
    # （生产 torch=2.15.0+cpu；PyPI/阿里云镜像只有 plain 2.15.0 wheel；净装与生产均须通过）
    g = got.split("+", 1)[0] if got else None
    v = ver.strip().split("+", 1)[0]
    if g != v:
        bad.append("%s 期望 %s 实际 %s" % (name.strip(), ver.strip(), got))
if bad:
    print("依赖版本与 requirements.txt 不一致：" + "; ".join(bad))
    sys.exit(1)
PYCHK
then
  fail "mem0 依赖版本与 requirements.txt 不一致（修：$PY -m pip install -r $ROOT/requirements.txt）"
fi
say "mem0 依赖齐且版本与 requirements.txt 一致：$PY"

if [ "$CHECK_ONLY" = "1" ]; then
  say "--check 完成（未起服务）"
  exit 0
fi

# ── ⑥ 起服务（已有健康实例则复用，不重复起）──
if curl -fsS -m 3 "$BASE/health" >/dev/null 2>&1; then
  say "mem0-api 已在跑（$BASE），复用"
else
  say "启动 mem0-api：$PY tools/mem0-api.py --port $PORT"
  nohup "$PY" "$ROOT/tools/mem0-api.py" --port "$PORT" > "$ROOT/.mem0-api-init.log" 2>&1 &
  echo $! > "$ROOT/.mem0-api-init.pid"
  ok=0
  for _ in $(seq 1 60); do
    if curl -fsS -m 2 "$BASE/health" >/dev/null 2>&1; then ok=1; break; fi
    sleep 1
  done
  [ "$ok" = "1" ] || fail "mem0-api 起不来（见 $ROOT/.mem0-api-init.log）"
fi
say "mem0-api 健康检查通过：$BASE/health"

# ── ⑦ 写入 + 查询一条测试记录（干净 DB 也能查到）──
MARK="init-test-$(date +%Y%m%d%H%M%S)"
ADD="$(python3 - "$BASE" "$MARK" <<'PY'
import json, sys, urllib.request
base, mark = sys.argv[1], sys.argv[2]
payload = json.dumps({"text": "SmartAG init 自检记录 %s" % mark, "user_id": "smartag-init-test", "scope": "private"}).encode()
req = urllib.request.Request(base + "/add", data=payload, headers={"content-type": "application/json"})
print(urllib.request.urlopen(req, timeout=60).read().decode())
PY
)" || fail "写入失败：$ADD"
echo "$ADD" | grep -q "$MARK" || fail "写入返回里没有标记 $MARK：$ADD"
say "写入成功：$ADD"

SEARCH="$(python3 - "$BASE" "$MARK" <<'PY'
import json, sys, urllib.request
base, mark = sys.argv[1], sys.argv[2]
payload = json.dumps({"query": "SmartAG init 自检记录 %s" % mark, "user_id": "smartag-init-test", "scope": "private", "limit": 3}).encode()
req = urllib.request.Request(base + "/search", data=payload, headers={"content-type": "application/json"})
print(urllib.request.urlopen(req, timeout=60).read().decode())
PY
)" || fail "查询失败：$SEARCH"
echo "$SEARCH" | grep -q "$MARK" || fail "查询没查回刚写入的标记 $MARK：$SEARCH"
say "查询查回刚写入的记录 ✔"

say "初始化完成：服务在 $BASE（pid $(cat "$ROOT/.mem0-api-init.pid" 2>/dev/null || echo '已有进程')）"
