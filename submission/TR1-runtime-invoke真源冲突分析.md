# TR1 · runtime-invoke 两份真源冲突分析（独立校验件）

> **校验 AG**：ipd-verifier（独立校验，非编排者）
> **实测时间**：2026-10-06 21:30（Asia/Shanghai）
> **纪律**：只复算事实，**不裁决「哪份是 TR1 冻结真源」**；vcompany 只读执行，未改任何 vcompany 文件；未改门禁脚本；未自签 verdict。
> **对应缺陷**：`data/qa-defect-log.jsonl` QA-TR1-003（更新证据）、QA-TR2-032（新增，生产路径缺口）

---

## 0. 两份真源指纹（实测）

| 项 | vcompany 份 | SmartAG 份 |
|---|---|---|
| 路径 | `/home/cx/vcompany/data/schemas/runtime-invoke-v1.schema.json` | `/home/cx/smartag/submission/runtime-invoke-v1.schema.json` |
| mtime | 2026-05-26 15:13:58 +0800 | 2026-10-06 03:11:39 +0800 |
| sha256 | `022520031de0c8d9a2cc098b8fdb7c9b3dd1741e5ba78af1c5eee3c0db0302e6` | `c268cf6c5f6906077c36126f038d971db1157c3d1d73f8aea9d62dfeb68dc926` |
| `$schema` draft | draft-02020-12 | draft-07 |
| `$id` | `https://vcompany.local/schemas/runtime-invoke-v1.json` | 无 |
| title | `RuntimeInvokeV1` | `runtime-invoke-v1 (SmartAG adapter)` |
| properties 数 | **9** | **18** |
| required 数 | **4** | **5** |
| `additionalProperties` | 未声明（开放） | **false**（封闭） |
| `definitions` | 有（`RunHandle`、`InvokeResult`） | 无 |

复算命令：

```bash
sha256sum /home/cx/vcompany/data/schemas/runtime-invoke-v1.schema.json \
          /home/cx/smartag/submission/runtime-invoke-v1.schema.json
jq -r '.properties|keys|length' /home/cx/vcompany/data/schemas/runtime-invoke-v1.schema.json
jq -r '.properties|keys|length' /home/cx/smartag/submission/runtime-invoke-v1.schema.json
jq -r '.additionalProperties' /home/cx/smartag/submission/runtime-invoke-v1.schema.json   # → false
```

---

## 1. properties 集合（机械复算）

```bash
V=/home/cx/vcompany/data/schemas/runtime-invoke-v1.schema.json
S=/home/cx/smartag/submission/runtime-invoke-v1.schema.json
jq -n --slurpfile a $V --slurpfile b $S '
  ($a[0].properties|keys) as $A | ($b[0].properties|keys) as $B |
  {only_vcompany: ($A-$B), only_smartag: ($B-$A), both: ($A - ($A-$B))}'
```

实测输出：

```json
{
  "only_vcompany": [],
  "only_smartag": ["acceptance","actor","persona","profile","retry","routeHint","task","taskId","tier"],
  "both": ["agentId","attemptNumber","business","maxAttempts","mode","prompt","taskName","timeoutMs","traceId"]
}
```

**事实 1**：SmartAG 份的 properties 是 vcompany 份的**严格超集**（`only_vcompany = []`，多出 9 个字段）。

### 1.1 共有 9 字段逐条对照（定义是否一致）

复算命令：

```bash
jq -n --slurpfile a $V --slurpfile b $S '
  ($a[0].properties) as $P | ($b[0].properties) as $Q |
  [ ($P|keys) - (($P|keys) - ($Q|keys)) | .[] | {field:., same: ($P[.] == $Q[.])} ]'
```

实测：9 个共有字段 `same` 全部为 **false**。逐条差异：

| 字段 | vcompany 定义 | SmartAG 定义 | 差异性质 |
|---|---|---|---|
| `agentId` | string，**required** | string，可选（L28） | required 差集 |
| `prompt` | string，**required** | string，可选（L29） | required 差集 |
| `taskName` | string | string（仅多了 description） | 语义一致，文本不同 |
| `traceId` | string，`format: uuid` | string，无 format（L10） | 约束收紧差 |
| `attemptNumber` | integer，min 1，**default 1** | integer，min 1，无 default（L33） | default 差 |
| `maxAttempts` | integer，min 1，**default 3** | integer，min 1，无 default（L34） | default 差 |
| `mode` | enum `["async","sync"]` | enum `["sync","async","shadow","active"]`（L31） | SmartAG 为超集；且 enum 含 `active` 与其自身 description 里「INV-4 禁直写 active」存在张力 |
| `timeoutMs` | integer，**min 1000**，default 600000 | integer，**min 0**，无 default（L32） | 直接冲突：SmartAG 允许 500，vcompany 拒绝 |
| `business` | props `{projectId,taskId,stepId,activityId,beatId}`，required `[projectId,taskId]` | props 同上 **+ `flowId`**，required 同（L13-21） | SmartAG 为超集；required 一致 |

### 1.2 required 集合差集

```bash
jq -n --slurpfile a $V --slurpfile b $S '
  ($a[0].required) as $RA | ($b[0].required) as $RB |
  {only_vcompany_req: ($RA-$RB), only_smartag_req: ($RB-$RA), both_req: ($RA - ($RA-$RB))}'
```

实测：

```json
{"only_vcompany_req":["agentId","prompt"],
 "only_smartag_req":["taskId","task","actor"],
 "both_req":["business","traceId"]}
```

**事实 2**：两份 required 集合互不包含 → 两份契约在「必填字段」层面**互不兼容**。

---

## 2. 交叉校验实测（`jsonschema 4.10.3`，可复算）

两份 schema 自身均合法：`Draft202012Validator.check_schema(V) → None`、`Draft7Validator.check_schema(S) → None`。

探针实例（基线 = 两份 required 的交集实例）：

```json
{"agentId":"chenxiaojiu","prompt":"x","taskName":"t",
 "traceId":"11111111-1111-1111-1111-111111111111",
 "attemptNumber":1,"maxAttempts":3,"mode":"async","timeoutMs":600000,
 "business":{"projectId":"p1","taskId":"t1"},
 "taskId":"t1","task":"评审","actor":"chenxiaojiu@vcompany.local"}
```

| 探针 | 在 vcompany 份 | 在 SmartAG 份 | 说明 |
|---|---|---|---|
| 仅 canonical 实例（按 vcompany 冻结契约构造） | **true** | **false** | SmartAG 拒绝原因：`'taskId' is a required property`、`'task' is a required property`、`'actor' is a required property` |
| 仅 SmartAG 实例（不含 agentId/prompt） | **false** | **true** | vcompany 拒绝原因：`'agentId' is a required property`、`'prompt' is a required property` |
| 交集实例（两份 required 都满足） | true | true | 唯一同时成立的形态 |
| `timeoutMs = 500` | **false** | true | 约束冲突实测 |
| `mode = "shadow"` | **false** | true | enum 冲突实测 |
| `business` 含 `flowId` | true | true | SmartAG 超集，不冲突 |
| `traceId = "tr-1"`（非 uuid） | true | true | vcompany 的 `format: uuid` 在 jsonschema 默认不强制（需 `format` 校验器） |
| `attemptNumber = 0` | false | false | 一致 |
| 顶层加 `cognitionConfig` | true | **false** | SmartAG `additionalProperties: false` 拒绝任何未声明字段 |

复算命令（可直接跑）：

```bash
python3 - <<'PY'
import json, jsonschema
V=json.load(open('/home/cx/vcompany/data/schemas/runtime-invoke-v1.schema.json'))
S=json.load(open('/home/cx/smartag/submission/runtime-invoke-v1.schema.json'))
base={"agentId":"chenxiaojiu","prompt":"x","taskName":"t","traceId":"11111111-1111-1111-1111-111111111111",
      "attemptNumber":1,"maxAttempts":3,"mode":"async","timeoutMs":600000,
      "business":{"projectId":"p1","taskId":"t1"},"taskId":"t1","task":"评审","actor":"chenxiaojiu@vcompany.local"}
for name,inst in [("canonical-only",{k:v for k,v in base.items() if k not in ("taskId","task","actor")}),
                  ("smartag-only",{k:v for k,v in base.items() if k not in ("agentId","prompt")}),
                  ("timeoutMs=500",dict(base,timeoutMs=500)),
                  ("mode=shadow",dict(base,mode="shadow")),
                  ("extra field",dict(base,cognitionConfig={"x":1}))]:
    print(name, jsonschema.Draft202012Validator(V).is_valid(inst), jsonschema.Draft7Validator(S).is_valid(inst))
PY
```

**事实 3**：vcompany 的 L2 门禁 `python3 /home/cx/vcompany/scripts/qa-arch-contract-l2.py` 实测 **PASS**（`PASS arch-contract L2 schema ↔ baseline`），但其 `ROOT = Path(__file__).resolve().parents[1]` 硬编码指向 vcompany monorepo，`SCHEMA = ROOT / "data/schemas/runtime-invoke-v1.schema.json"`（脚本 :8-10），**不读 SmartAG 份** → 该 PASS 不能证明 SmartAG 契约一致（与 QA-TR1-001 同根因）。

---

## 3. 决策表（**不由校验 AG 裁决**，需总裁/VP 定权威）

| 选项 | 语义 | 影响（可复算后果） | 可复算判据（复跑命令 → 期望） |
|---|---|---|---|
| **A：vcompany 为权威，SmartAG 收敛到 9 props** | SmartAG 份删 9 个扩展字段（`taskId/task/actor/persona/profile/tier/acceptance/routeHint/retry`），或把它们下沉到 `business` / 单独的建单契约 | SmartAG 现有依赖断：`taskId` 是幂等键（SmartAG schema L9 description 引 §5.6）、`acceptance` 是 OR-SAG-004 验收载体（L48）、`retry.errorCode` 是 DFX 可观测字段 → 需迁移落格位置；`required` 需改为 vcompany 的 4 项 | `jq -n --slurpfile a $V --slurpfile b $S '($b[0].properties|keys) - ($a[0].properties|keys) == []'` → **true**；且 `($a[0].required) == ($b[0].required)` → **true**；交叉校验：canonical-only 实例两份都 valid → **true** |
| **B：SmartAG 为权威，vcompany 扩到 18 props** | vcompany 冻结件被改写（TR1 已冻结，见 `data/arch-contract-baseline.json` `invokeRequestFields` 仅 5 项） | 需改版留痕 + 总裁/VP 联签（QA-TR2-031 教训：判据/冻结件改动必须留痕）；`arch-contract-baseline.json` 与 schema 需同步；`qa-arch-contract-l2.py` 的 `INVOKE_FIELDS`（:14-17）需扩 | `jq -n --slurpfile a $V --slurpfile b $S '($a[0].properties|keys) - ($b[0].properties|keys) == []'` → **true**；`python3 /home/cx/vcompany/scripts/qa-arch-contract-l2.py` → **exit 0**；`jq -r '.invokeRequestFields|keys|length' data/arch-contract-baseline.json` 与 schema props 数一致 |
| **C：分层（vcompany 最小契约 + SmartAG 超集，声明版本）** | 两份并存，vcompany 定义最小必填契约，SmartAG 声明为 `runtime-invoke-v1.x` 超集并写映射表 | 改动最小：SmartAG 已是 props 超集（实测 `only_vcompany = []`）；但需解决 3 处硬冲突：① required 差集（2 项 vs 3 项）；② 9 个共有字段约束不一致（`timeoutMs` min 1000 vs 0、`mode` enum、`traceId` format、两个 default）；③ 返回契约 `RunHandle`/`InvokeResult` 在 SmartAG 侧无真源 | `($b[0].properties|keys) - ($a[0].properties|keys) == []` 的补集成立（即 SmartAG ⊇ vcompany）→ **当前已 true**；共有字段约束一致：`jq -n ... '[($P|keys) - (($P|keys)-($Q|keys)) | .[] | select($P[.] != $Q[.])] | length'` → 需降到 **0**（当前实测 **9**）；交叉校验：canonical-only 实例两份都 valid → 需 SmartAG 把 `agentId`/`prompt` 加入 required 或 vcompany 放宽（当前 **false**） |

**校验 AG 不下结论**：三份选项的机械判据都可复算，选哪份为「TR1 冻结真源」是权限性决定（总裁/VP），不是事实性决定。

---

## 4. 缺陷登记（已落格，不重复登记）

| defect_id | 动作 | status | 关键证据（本次复算） |
|---|---|---|---|
| **QA-TR1-003** | 更新（不新增） | open | 两份 properties 差集 `only_vcompany=[] / only_smartag=[9 项]`；required 差集 `[agentId,prompt]` vs `[taskId,task,actor]`；9 个共有字段定义全部不一致；交叉校验 canonical 实例被 SmartAG 拒（缺 taskId/task/actor）、SmartAG 实例被 vcompany 拒（缺 agentId/prompt）；vcompany `qa-arch-contract-l2.py` PASS 但只扫 vcompany 自身 |
| **QA-TR2-032** | 新增 | open | 见 §5：`DEGRADE-CONTRACT.md` §3 判据引用的生产路径实测不存在，插件未挂进任何 profile |

复算命令：

```bash
python3 -c "
import json
rows=[json.loads(l) for l in open('/home/cx/smartag/data/qa-defect-log.jsonl',encoding='utf-8')]
print([ (r['defect_id'], r['status']) for r in rows if r['defect_id'] in ('QA-TR1-003','QA-TR2-032') ])"
```

---

## 5. 附：降级契约生产路径实测（同一件内登记，对应 QA-TR2-032）

| 复算项 | 命令 | 实测 | 结论 |
|---|---|---|---|
| 生产 trace 目录 | `ls /home/cx/.dsh-02/logs/cognition` | `No such file or directory` | 不存在 |
| `$DSH_HOME` 实际值 | `env \| grep DSH_HOME` | `DSH_HOME=/home/cx/.dsh-02` | 路径解析正确，只是目录未创建 |
| 插件侧路径 | `grep -n 'tracePath\|degradeFile' plugins/cognition/index.js` | L77 `tracePath: '$DSH_HOME/logs/cognition'`；L583-584 `degradeFile = join(resolveTok(cfg.tracePath), 'degrade.jsonl')`；L620-621 `mkdirSync(dirname(f), {recursive:true})` + `appendFileSync` | **代码路径正确**：写时会建目录 |
| 配置侧路径 | `grep -n 'tracePath' config/cognition.json` | L17 `"tracePath": "$DSH_HOME/logs/cognition"` | 与代码一致 |
| 插件是否挂进 profile | `grep -rn "cognition" /home/cx/.dsh-02/profiles/` | **0 命中**；`profiles/web/plugins/` 只有 `cursor-provider.js`、`lossless-input-compress.js`；`profiles/web/cordis.yml` 为 `[]`（树由 `cordis.patch.yml` 组合） | 插件未挂进任何 profile → 生产环境从未加载 |
| 生产路径机制实测（隔离复现） | `DSH_HOME=/tmp/cog-prod-sim node harness.mjs cfg.json`（真 bge-m3 @11434，4 步 no_hit） | 生成 `/tmp/cog-prod-sim/logs/cognition/degrade.jsonl`（2 行，`consecutiveNoHit` 3 与 4，`hint` 非空）+ `trace-261006.jsonl` | 机制成立；缺口不在代码 |

### 材料性缺口（AG 可补，不需签字）

1. `DEGRADE-CONTRACT.md` §3 判据引用的生产路径未写「当前不存在」的留痕 → 可补一句实测状态与复算命令。
2. 插件未挂进任何 profile：挂点配置（`cordis.patch.yml` / `profiles/*/plugins/`）是工程件，AG 可补挂点并复跑。
3. 真模型端到端复测已存在（`degrade-contract-real-test.py`，实测 PASS=37 FAIL=0 exit 0），可把该复算命令写进 §3 判据列，使判据可复算。

### 权限性缺口（需 VP/总裁签字或授权，AG 不自签）

1. `DEGRADE-CONTRACT.md` §5 verdict 签字栏（L81-82）仍空：「契约可采纳 ☐ Go ☐ No-Go | ______」「实现排期 ☐ Go ☐ No-Go | ______」；L84 明确「签字栏留空：按 §15 不自签，待总裁/主编裁决」。
2. §6.2 口径 A（进程内，现状）vs 口径 B（持久化到 store 元数据）未定 → 需 VP 定口径。
3. 挂进生产 profile 属于运行时拓扑变更（影响宿主进程），需授权；校验 AG 不改动 `/home/cx/.dsh-02` 运行时配置。
4. runtime-invoke 两份真源哪份为权威（§3 决策表 A/B/C）→ 需总裁/VP 裁决。

---

## 6. 复算附录（全部命令）

```bash
# 指纹
sha256sum /home/cx/vcompany/data/schemas/runtime-invoke-v1.schema.json \
          /home/cx/smartag/submission/runtime-invoke-v1.schema.json

# properties / required 差集
V=/home/cx/vcompany/data/schemas/runtime-invoke-v1.schema.json
S=/home/cx/smartag/submission/runtime-invoke-v1.schema.json
jq -n --slurpfile a $V --slurpfile b $S '($a[0].properties|keys) as $A|($b[0].properties|keys) as $B|{only_vcompany:($A-$B),only_smartag:($B-$A),both:($A-($A-$B))}'
jq -n --slurpfile a $V --slurpfile b $S '($a[0].required) as $RA|($b[0].required) as $RB|{only_vcompany_req:($RA-$RB),only_smartag_req:($RB-$RA),both_req:($RA-($RA-$RB))}'
jq -n --slurpfile a $V --slurpfile b $S '($a[0].properties) as $P|($b[0].properties) as $Q|[($P|keys)-(($P|keys)-($Q|keys))|.[]|{field:.,same:($P[.]==$Q[.])}]'

# 交叉校验（见 §2 命令）
# vcompany L2 门禁（只读执行）
python3 /home/cx/vcompany/scripts/qa-arch-contract-l2.py
```
