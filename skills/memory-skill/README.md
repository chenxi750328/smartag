# memory-skill —— vcompany 记忆层（平台无关）

一套接口，多个 Agent 平台共用同一份记忆：DSH / Cursor / OpenClaw / 自研均可。

## 两种东西

| 前缀 | 是什么 | 用在哪 |
|---|---|---|
| `mem_*` | 记忆条目（一句事实/决策/进度） | 记住决定、约定、教训 |
| `file_*` | 文件（md/代码/图片/PDF/压缩包） | 存原件、切片检索、回原文 |

## 快速开始

```bash
./install.sh                     # 装到 ~/.dsh-02/skills、~/.claude/skills、~/.openclaw/skills
export MEM_AG=chenxiaojiu        # 你的编制 id
python3 scripts/memctl.py list --limit 5
python3 scripts/memctl.py create --text "陈正共是类脑项目 PL" --scope company
python3 scripts/memctl.py search --query "端口契约" --evidence
```

## 平台接法

- **DSH**：内置插件 `@vcompany/dsh-memory-mem0`（10 个工具，含 ag_id）
- **MCP 平台**：`python3 tools/mcp/memory_server.py --ag <编制id>`
- **命令行**：`scripts/memctl.py`

详见 `SKILL.md`（用法与纪律）与 `INSTALL.md`（安装与排错）。

## 版本

见 `VERSION`。
