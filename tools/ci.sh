#!/bin/bash
# ci-template.sh —— 逐项目 CI 同构模板（TSK-DEL-0970 · 四区分离与 CI/CD）
# 用法：复制为 <项目根>/tools/ci.sh，只填下面「变量区」四个变量，然后 bash tools/ci.sh
# 母本：dptest tools/ci.sh 的最小可复制集（静态检查 + 四区机检 + 项目测试）
# 真源：docs/04-ops/四区分离与CI-CD建设方案_V1.md §3（开发区→测试区→预发区→生产区）
# 退出码：0=全绿；非 0=有失败（红项逐条列出，供 hook/timer/人工使用）
#
# ══════════ 变量区（项目只填这里） ══════════
PROJECT_NAME="SmartAG"            # 项目名（如 SmartAG）
PROJECT_ROOT="/home/cx/smartag"            # 项目根目录绝对路径
ZONES_CHECK_CMD="python3 /home/cx/dptest/.worktrees/tsk-0969/tools/zones-check.py --policy /home/cx/dptest/.worktrees/tsk-0969/data/git-policy.json --project smartag"                         # 可选：四区机检命令（如 python3 /home/cx/dptest/tools/zones-check.py --project smartag）；留空=跳过并记待补
PROD_VERSION_CMD="python3 /home/cx/dptest/.worktrees/tsk-0969/tools/prod-version-check.py --policy /home/cx/dptest/.worktrees/tsk-0969/data/git-policy.json --project smartag"
CI_TEST_CMD="python3 src/engine/artifacts/rt-001-item-count.test.py"                             # 项目单元/固定冒烟命令（如 python3 -m pytest tests -q）；留空=跳过并记待补
# ══════════ 变量区完 ══════════

set -uo pipefail
# 测本提交，不测 PROJECT_ROOT 上另一份检出。
CI_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$CI_ROOT" || exit 1
pass=0; fail=0
run(){ local name="$1"; shift
  if out=$("$@" 2>&1); then echo "  ✅ $name"; pass=$((pass+1))
  else echo "  ❌ $name"; echo "$out" | tail -6 | sed 's/^/       /'; fail=$((fail+1)); fi
}
skip(){ echo "  ⚠️  $1 ⇒ 【无自动检查·待补】"; }

echo "=== CI[$PROJECT_NAME] $(date '+%F %T') ci_root=$CI_ROOT live=$PROJECT_ROOT ==="

echo "[1] 静态检查（语法）"
run "Python 语法（tools/*.py scripts/*.py）" bash -c 'n=0; for f in tools/*.py scripts/*.py; do [ -f "$f" ] || continue; n=$((n+1)); python3 -c "import ast,sys;ast.parse(open(sys.argv[1]).read())" "$f" || exit 1; done; echo "checked=$n"'
run "Shell 语法（tools/*.sh scripts/*.sh）" bash -c 'n=0; for f in tools/*.sh scripts/*.sh; do [ -f "$f" ] || continue; n=$((n+1)); bash -n "$f" || exit 1; done; echo "checked=$n"'

echo "[2] 四区声明机检（zones-check）"
if [ -n "$ZONES_CHECK_CMD" ]; then run "zones-check（$PROJECT_NAME）" bash -c "$ZONES_CHECK_CMD"; else skip "zones-check 未配置（变量区 ZONES_CHECK_CMD）"; fi
if [ -n "$PROD_VERSION_CMD" ]; then run "prod-version-check（$PROJECT_NAME）" bash -c "$PROD_VERSION_CMD"; else skip "prod-version-check 未配置（变量区 PROD_VERSION_CMD）"; fi

echo "[3] 项目测试（单元/固定冒烟）"
if [ -n "$CI_TEST_CMD" ]; then run "$PROJECT_NAME 测试集" bash -c "$CI_TEST_CMD"; else skip "项目测试未配置（变量区 CI_TEST_CMD）"; fi

echo "--- CI[$PROJECT_NAME] 结果：pass=$pass fail=$fail ⇒ $([ "$fail" = 0 ] && echo PASS || echo FAIL)"
[ "$fail" = 0 ]
