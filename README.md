# SmartAG — AG 路由、度量与编制管理

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

一个把「哪个 AG 用哪个模型跑哪条任务」做成**可度量、可验证**的系统。

## 为什么存在

多 AG 协作有三个互相纠缠的问题：

1. **路由**：任务该走本地模型还是远端模型？
2. **度量**：路由选对了没有？依据是什么？
3. **编制**：AG 的身份、能力域、所有权与模型绑定——应该解耦。

本项目把这三件事拆开，并给出可运行的实现。

## 核心结论（实测，不是设想）

| 结论 | 证据 |
|---|---|
| 用文本长度/关键词分档不可靠 | 30 条真实任务，启发式准确率 63.3% |
| 加 LLM 裁决不提升准确率 | 两阶段 63.3% vs 启发式 63.3%，裁决触发率 50% |
| 分档必须来自建单时的类型标签 + 验收标准 | 15 条任务里只有 4 条可机械验证 |
| 「尽量用本地算力」有明确代价 | 小任务：本地 9.0 s vs flash 3.19 s（2.8×） |
| 质量信号已存在，只是未结构化 | git 历史里 `dispatch-check: exec PASS/FAIL` 共 14 条，返工率 0–80% |

## 目录

```
src/gateway/     Cursor 多后端路由网关（一个 URL，多后端，按 model id 路由）
src/router/      DSH 插件：子代理后端可见性 + route_advice 分档工具
src/engine/      确定性推理引擎：约束验证 + artifact 注册与执行门禁
src/metrics/     校准、盲评裁判、verdict 提取、WO 验收审计
data/            能力 registry、标注集、决策账本、校准结果、artifact registry
docs/            TR1/TR2 + 架构、路由策略、度量方法、推理引擎、AG 编制
site/            8300 度量面板
tests/           41 个用例
```

## IPD 门材料

- **TR1**：`docs/05-TR1-architecture.md` — 领域架构、adapter、NFR、决策箱、风险
- **TR2**：`docs/06-TR2-decomposition.md` — 8 个 OR → 11 个 FEATURE → 31 条 SR，每条带可机械验证的验收标准

## 快速开始

```bash
# 0. 干净 clone 初始化（TSK-DEL-1128）：建 node_modules 软链、DSH_HOME/sessions/token、
#    装 mem0 依赖（版本锁在 requirements.txt：mem0ai==2.2.1 / fastembed==0.9.1 / qdrant-client==1.20.0
#    / torch==2.15.0+cpu / transformers==5.22.1，后两者为 mem0-api HuggingFace reranker 所需；
#    torch +cpu 的 wheel 在 pytorch 官方 CPU 索引，init 自动带 --extra-index-url
#    https://download.pytorch.org/whl/cpu，手动 pip 安装需同参数）、
#    起 mem0-api(8766)、写入并查询一条测试记录（scope=private，不污染共享库）
#    国内网络提示（QA 2026-12-27 实测：pypi.org 25s 超时、阿里云镜像 200）：
#    export PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/ 后再跑 init（pip 遵循该环境变量）
bash scripts/init-runtime.sh
bash scripts/init-runtime.sh --check      # 只查依赖/路径/版本锁，不起服务
python3 scripts/verify-runtime-paths.py   # 路径自检（缺哪个路径/环境变量逐条报，非零退出）

# 1. 起网关（多后端路由）
python3 src/gateway/gateway.py            # 0.0.0.0:8100，token 鉴权

# 2. 跑经验校准：同一任务跑 local/flash/pro
python3 src/metrics/cog-calibrate.py
python3 src/metrics/cog-calibrate-report.py

# 3. 盲对比裁判（解决「没有客观判据」）
python3 src/metrics/cog-judge.py

# 4. 提取真实质量信号
python3 src/metrics/cog-verdict-from-git.py --repo <你的项目>

# 5. 审计 WO 是否有验收标准（只读）
python3 src/metrics/wo-audit.py

# 6. 测试
python3 -m unittest discover -s tests -v
```

## 依赖矩阵

| 组件 | 必需 | 版本 | 说明 |
|---|---|---|---|
| `src/gateway/gateway.py` | Python | 3.10+ | 仅标准库（http.server / urllib / json / re） |
| | 网络 | 可达 `api.deepseek.com` | 远端后端；若走代理需设 `https_proxy` |
| | 凭据 | `~/.dsh/.credentials.yaml` | DeepSeek key；可用 `DS_KEY_FILE` 覆盖 |
| | 本地模型 | Strata 或 Ollama 在跑 | `127.0.0.1:8080` / `127.0.0.1:11434` |
| `src/metrics/cog-golden.py` | `zstd` CLI | 1.4+ | 会话日志是多帧 zstd，Python 3.12 的 zlib 不支持 zstd |
| | 会话目录 | `$DSH_HOME/sessions`（**示例**：本机缺省 `~/.dsh-02/sessions`） | 可用 `SESSIONS` / `DSH_HOME` 环境变量覆盖；不再硬编码绝对路径 |
| `src/metrics/cog-judge.py` | Python | 3.10+ | 标准库 |
| `src/metrics/cog-verdict-from-git.py` | `git` | 任意 | 只读 `git log` |
| `src/metrics/wo-audit.py` | Python | 3.10+ | 只读 WO JSON |
| `src/router/` | Node | 18+ | 需要全局 `fetch` |
| | DSH | 0.2 bundle 契约 | host 半 `export { apply }` + `export const inject`；浏览器半经 `window.__ModuleLoader__` |
| `site/serve.py` | Python | 3.10+ | 标准库 |

环境变量：

| 变量 | 默认 | 作用 |
|---|---|---|
| `DSH_HOME` / `DSH02_HOME` | `~/.dsh-02`（示例；按机器） | DSH 运行家目录，所有下表的路径默认值由它推导（不再硬编码绝对路径） |
| `SESSIONS` | `$DSH_HOME/sessions` | 会话目录（cog-golden / router 用） |
| `GATEWAY_PORT` | 8100 | 网关端口 |
| `GATEWAY_TOKEN_FILE` | `$DSH_HOME/gateway-token`（缺省 `~/.dsh-02/gateway-token`，示例） | 鉴权 token 文件（自动生成） |
| `DS_KEY_FILE` | `~/.dsh/.credentials.yaml`（示例） | DeepSeek key 来源 |
| `GATEWAY_UPSTREAM_PROXY` | 空 | 远端后端代理 |
| `SMARTAG_PORT` | 8300 | 度量面板端口 |
| `MEM_EXTRACT_SESSION_GLOB` | `$DSH_HOME/sessions/*/*/session.v4.jsonl.zstd` | memory-extract 会话日志 glob |

> 上面带 `~/.dsh-02` 的值都是**示例**（默认值/本机常见位置），一律可用对应环境变量覆盖。

## 测试

21 个用例，覆盖上下文剥离、分档边界、中文关键词匹配（回归：`\b` 不匹配中文）、WO id 提取、约束解析与条数统计。

已知局限被写成测试而非 bug：`把三个文件里的重复函数合并并更新测试` 会被判 trivial——这是启发式的固有缺陷，也是经验校准存在的原因。

## 设计原则

- **路由与编制分离**：AG 声明能力域与所有权，不写死模型。
- **分档来自建单，不来自文本猜测**：建单时写 `tier` + 验收标准。
- **任何策略必须有 verdict**：没有判定，成本优化毫无意义。
- **只读边界**：度量工具不修改被度量的项目。

## 状态（实测）

- 网关：运行中，三条后端实测通过
- 校准：30 任务 × 3 后端 = 90 次调用完成 → `data/cheapest-sufficient.json`
- 分档器：21 个测试用例通过；启发式准确率 63.3%
- 裁判：已实现并跑 102 次；**一致率仅 7.7%，单裁判不能作为质量真值**
- 确定性引擎：已实现，41 测试通过；同一输入恒等结论
- Artifact 门禁：未验证不加载，不能自证
- 质量锚点：git `dispatch-check` 里的 PASS/FAIL，返工率 0–80%

## License

MIT
