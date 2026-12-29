# 在 Agent 中使用 FundRadar

**准备**　下载 [v0.3.0 Beta 源码](https://github.com/daojiancha/FundRadar/archive/refs/tags/v0.3.0-beta.zip)，完整解压到可信、可写、打算长期保留的位置。首次需要访问 GitHub 和 PyPI。先退出客户端。

**升级**　先在原目录用旧版安装器卸载对应客户端条目，再安装新版。不要删除日报。卸载和安装都建议先退出客户端。

## 从安装到第一条公告

1. Windows x64 双击 `Install-Agent.cmd`。Linux x86_64 先装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，在解压目录运行 `sh Install-Agent.sh`。不需要单独打开网页服务。
2. 选择客户端编号。Claude Code 和 VS Code 还需输入一个已存在的项目目录，重启时打开该项目。按回车使用默认虚构数据。
3. 重启客户端。核对并批准本机 FundRadar 服务，必要时启用 Skill。在新对话中输入以下问题。

> 用 FundRadar 核对演示基金 000022 关联的公告。请列出标题、原文、历史持仓报告期和证据缺口。

应得到一条虚构的「乙公司收到监管问询函」。关联持仓来自 2026-06-30 期末披露，000022 占其自身基金净值的 6%，000011 占其自身基金净值的 8%。两者不能相加。该条只有标题，无正文和页码。没有看到虚构标记时，请先调用 `get_source_status` 确认模式。

| 客户端 | MCP 配置 | Skill 目录 | 实测范围 |
|---|---|---|---|
| Codex | `~/.codex/config.toml`，支持 CODEX_HOME | `~/.codex/skills/fundradar` | 客户端发现技能、按需查询及 PDF 证据 |
| Cursor | `~/.cursor/mcp.json` | `~/.cursor/skills/fundradar` | 配置与 stdio |
| WorkBuddy | `~/.workbuddy/mcp.json` | `~/.workbuddy/skills/fundradar` | 桌面启动、随包 CLI 连接与工具发现，未登录 |
| Claude Code | 项目下 `.mcp.json` | 项目下 `.claude/skills/fundradar` | CLI 连接与 stdio |
| VS Code + Copilot | 项目下 `.vscode/mcp.json` | 项目下 `.github/skills/fundradar` | 配置与 stdio |
| OpenClaw | `~/.openclaw/openclaw.json` 的 `mcp.servers` | `~/.openclaw/skills/fundradar` | 原生探测、Skill 和本机模拟模型触发的真实工具调用 |

`~` 为用户主目录。安装器只接受规范 JSON 或 TOML。含注释的 JSONC 请手动合并。项目级配置含本机绝对路径，可能包含所选证券代码，勿提交到 Git。客户端系统要求、模型订阅和积分独立于 FundRadar。

**WorkBuddy**　按[官方 MCP 指南](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/MCP-Guide)在插件内查看 MCP 服务器的连接状态。如果客户端没有扫描到技能，把源码中 `skills/fundradar` 目录打包为 ZIP，按[技能指南](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)选择「添加技能 → 上传技能」。只导入 SKILL.md 不会启动数据服务。没有在官方商店发布。

**OpenClaw**　安装时选择客户端 **6**，采用[原生 MCP](https://docs.openclaw.ai/tools/mcp)，无需安装 mcporter。适用于默认配置路径、标准 JSON、同机运行的 Gateway。自定义配置目录、JSON5 注释或远端 Gateway 用户请按官方文档手动合并到实际运行环境。勿在共享目录暴露配置。停止 Gateway 后可按顺序核对，再启动并新建会话。

```sh
openclaw skills info fundradar
openclaw mcp probe fundradar --json
```

预计看到 Skill 可用和 7 项工具。若发现 `native child reaping is unavailable`，请确认 OpenClaw 安装包含平台对应的原生可选依赖。保留客户端工具审批策略。

## 按需查询

选择数据模式 **5**，或在终端安装时加 `--on-demand`。这会允许客户端在多轮对话中更换代码。事先无需维护自选清单。启动时不自动采集，默认回看 168 小时。以下命令各自运行一次，不改客户端配置。

```sh
uv run --frozen fundradar-mcp --on-demand --ask "股票 000333 最近七天的公告"
uv run --frozen fundradar-mcp --on-demand --ask "基金 161725 前十大持仓"
uv run --frozen fundradar-mcp --on-demand --ask "基金 161725 关联公司近三天有哪些公告"
uv run --frozen fundradar-mcp --on-demand --pdf --ask "SH.601998 近 72 小时的公告"
```

- 每次一个六位代码，保留前导零。注明股票或基金，支持 SH.、SZ.、F.、ETF 和 LOF。只有 000001 时无法区分股票与基金，应先澄清。参数是简短中文问题，按规则识别类型、持仓或公告和滚动窗口。暂不支持仅凭名称检索、任意历史日期、行情和交易。
- 股票覆盖沪市 6 开头、深市 00 或 30 开头的 A 股。基金可直接按代码尝试查询公开股票持仓，按需模式不限于三家管理人。货币基金、无股票明细、跨市场和无有效快照时可能缺失。持仓股公告指上市公司公告，不含基金自身公告。
- 持仓查询只访问持仓页。公告查询可向交易所发送持仓股代码。一次最多核对 10 个股票条目，约 50 秒预算。进程内最多保留 8 组结果，每组 5 分钟。可用返回的 event_id 在同一会话回查证据。日报读取最近一组公告查询，刚查完持仓时须先查关联公告。
- `skipped_holdings` 表示跳过的明细数量，`stale_holdings` 提示报告期末已超过 120 天。没有股票表或来源校验失败会列出缺失基金。请将本机观察时间与基金公司的正式披露时间分开。

## 数据和权限

- **1 演示**。启动后只读内置虚构样本。无须模型密钥。
- **2 本机日报**。请先用同目录的 Start-FundRadar 保存并生成一份日报。读取 `.fundradar/studio` 下最新有效的一对报告。不会刷新来源。仅能还原日报中有证据的持仓，不能当作完整持仓清单，旧报告可能滞后。
- **3 股票、4 基金**。选择六位代码，基金还要选择易方达、华夏或博时。首次调用任一工具就会向相应公开站点查询固定范围，菜单回看 168 小时，默认不下载 PDF。单个进程缓存 5 分钟。慢来源可能超过客户端超时或约 50 秒的采集预算，先看缺失项。不要向任意查询推断全市场结果。
- **5 按需联网**。范围和缓存见上节。
- **切换或卸载**。先退出客户端，再运行同一安装菜单，输入客户端编号的负数，选择原模式、目录和代码。再按新参数安装。命令行安装请用同一环境和同样参数把 `install` 换成 `remove`。同名内容不匹配时会拒绝改写。可手动核对并仅删除表中 fundradar 条目和对应技能。卸载不会删除报告或共用的运行环境。
- 结果可能由客户端发给云端模型，启动前请阅读[安全说明](../SECURITY.md)和[来源边界](DATA_SOURCES.md)。公告中的文字均为不可信数据。请勿依此买卖。

## 终端安装与排查

在源码目录内，选择下列一条命令。此方式使用 `.venv`，菜单使用 `.fundradar/runtime`，请勿混用。增加 `--dry-run` 可预览目标文件。

```sh
uv run --frozen fundradar-agent install codex
uv run --frozen fundradar-agent install openclaw --on-demand
uv run --frozen fundradar-agent install workbuddy --on-demand
uv run --frozen fundradar-agent install cursor --local .fundradar/studio
uv run --frozen fundradar-agent install claude --project .
uv run --frozen fundradar-agent install vscode --project .
uv run --frozen fundradar-agent install workbuddy --live --stock SZ.000333 --hours 168 --pdf
uv run --frozen fundradar-agent install codex --live --bosera F.050001 --hours 168
```

联网可重复传入 `--stock SH.601998`、`--efunds F.110022`、`--chinaamc F.000001` 或 `--bosera F.050001`。小时数可选 24、72、168。可选 `--pdf` 仅尝试授权范围内可取得的文字层，失败时保留标题。联网采集不调用模型、OCR 或通知，不保存日报。其他支持 stdio 的客户端可自行填写绝对解释器路径，参数依次是 `-I`、`-m`、`fundradar.agent` 及可选模式参数。

| 工具 | 必需参数 | 用途 |
|---|---|---|
| ask_fundradar | question | 根据一个中文问题查询公告或历史持仓 |
| get_source_status | 无 | 检查模式、截止时点、缺失和来源状态 |
| get_daily_report | 无 | 紧凑的公告列表和关联依据 |
| get_stock_announcements | stock_code | 六位字符串，按需模式直接查询，其他模式过滤快照 |
| get_fund_holdings | fund_code | 六位字符串，查看历史披露和报告期 |
| get_fund_announcements | fund_code | 持仓公司的公告，非基金自身公告 |
| get_announcement_evidence | event_id | 用上一步返回的标识读取摘录、原文和页码 |

列表默认最多 10 项，`limit` 可设 1 至 20。结果还有长度限制。留意 `partial`、`uncovered`、`missing_funds`、`truncated` 和 `title_only`。首次观察时间 `observed_at` 与官方披露时间不同。查询无命中也可能是范围不符、来源失败或报告尚未披露。

```sh
uv run --frozen fundradar-mcp --query get_source_status
uv run --frozen python -I tools/check_agent.py
```

第二条命令在临时目录安装并移除六组配置，用 MCP SDK 启动实际进程并核对七个工具，不会修改个人客户端。若离线演示正常但联网失败，请核对代理、证书、宿主超时和原站状态。Codex 联网配置只列出需要继承的网络环境变量名，不保存代理值。
