# 在 Agent 中使用 FundRadar

[国内客户端配置、上传格式与市场许可](CHINA_AGENTS.md) · [中英文分享指南](COMMUNITY.md)

**安装前核对许可**　v0.7.0 Beta 使用 [MITNC-1.0](../LICENSE)。第 2 条排除 Anthropic, PBC 等主体。保留 Claude Code 适配，独立用户请按第 2(c) 条核对使用目的、文件传输和服务端留存。客户端支持列表只说明技术兼容性。[许可说明](LICENSING.md)

## 推荐方式 · 让 Agent 先试一条公告

准备 Windows x64 或 Linux x86_64、Git 和 Node.js 22.20+（推荐 24 LTS）。使用 [Vercel Skills CLI](https://github.com/vercel-labs/skills)，无需注册 npm。它会从当前 GitHub 主分支发现技能。若需固定本版，使用下方 ZIP。

```sh
npx skills add daojiancha/FundRadar --skill fundradar -g
```

按提示选择客户端。也可以追加 `-a codex` 或 `-a trae-cn`。全局安装会影响当前用户，已有同名技能时先核对来源，不要盲目覆盖。安装后重启客户端，允许助手在本机终端运行。**WorkBuddy** 可在「技能 → 添加技能 → 上传技能」导入[完整 ZIP](https://raw.githubusercontent.com/daojiancha/FundRadar/v0.7.0-beta/downloads/FundRadar-skill.zip)。保留 SKILL.md、LICENSE 和 scripts/setup.mjs。不能运行脚本的客户端请改用下方 MCP 菜单。

> 用 FundRadar 安装并验证本机环境。用虚构数据查询基金 000022 的持仓公司发了什么公告，列出报告期和证据缺口。

只导入 Skill 不会安装或执行程序。明确要求安装后，助手调用 [setup.mjs](../skills/fundradar/scripts/setup.mjs)。它优先复用本版独立环境，首次安装用系统 curl 下载固定摘要的安装器。如果没有 uv，临时下载经过 SHA-256 校验的 uv 0.13.9。Linux 需要 /usr/bin/curl，缺 uv 时还需要 /usr/bin/unzip。Windows 使用系统 curl 和 tar。需要能访问 GitHub、Python 运行时和 PyPI。uv 按锁文件构建本机环境。不要跳过校验或使用不可信镜像。首次自检应收到 1 条虚构的乙公司问询公告，只有标题。不要将技能发现、协议连通与模型回答混为一谈。

### 可核对的本机操作

在**已安装的技能目录**中运行下列独立命令，或让助手根据用户意图执行。路径包含空格时给脚本路径加引号。每条命令分别使用，不要一次执行所有操作。

| 目的 | 命令 |
|---|---|
| 首次准备或复测 | `node scripts/setup.mjs setup` |
| 无 MCP 的虚构查询 | `node scripts/setup.mjs ask "基金 000022 持仓股公告"` |
| 用户同意后单次联网 | `node scripts/setup.mjs ask "基金 161725 的前十大持仓" --on-demand` |
| 预览自选，明确保存才移除末尾选项 | `node scripts/setup.mjs configure --fund 161725 --stock 000333 --hours 24 --dry-run` |
| 核对本机自选与定时状态 | `node scripts/setup.mjs status` |
| 明确授权每日联网及时间后保存计划 | `node scripts/setup.mjs schedule --at 08:00 --confirm-network` |
| 打开同一数据目录的网页 | `node scripts/setup.mjs ui` |
| 保持前台监控或暂停计划 | `node scripts/setup.mjs monitor` 或 `node scripts/setup.mjs pause` |
| 仅配置 MCP，先预览再移除末尾选项 | `node scripts/setup.mjs connect codex --dry-run` |
| 移除相同模式的 MCP 条目，保留技能 | `node scripts/setup.mjs disconnect codex` |

自选写入用户主目录下的 `.fundradar/studio`，不迁移原源码目录的数据。已有不同配置会停止，请通过 ui 核对和修改。只保存自选不会开始联网。时区为北京时间，重复启用前先暂停，不会开启飞书或写入系统自启动。请保持 ui 或 monitor 运行，停止进程后不会继续执行。命令行参数可能留在 shell 历史中，勿输入账号、金额或密钥。

connect / disconnect 支持下方六个客户端，项目级参数和模式必须匹配。由 Skills CLI 安装的文件与其他客户端可能共享，请用它管理技能的更新与移除。不要混用两套安装入口。独立服务运行时保留在 `~/.fundradar/agents/v0.7.0-beta`。完整 MCP 菜单安装会直接提供工具和查询说明，无需 Node 辅助脚本。需要独立的 Agent 引导功能时应选择完整 Skill ZIP 或 Skills CLI。

## 传统安装方式 · 同时写入 MCP 与查询说明

新版安装器会在 SKILL.md 同目录写入 LICENSE。手动复制或打包 Skill 时请同时保留这两个文件。内容冲突时安装器会停止，修改过的文件请先人工核对。新版许可仅适用于新版副本，旧版继续适用原许可。

**WorkBuddy v0.5.0 / v0.5.1 / v0.6.0 单行安装升级**　退出客户端后，可用本版脚本直接运行原安装参数（例如 `workbuddy --on-demand`），也可用 `remove workbuddy --on-demand` 移除旧条目。仅处理原版 Skill、相同模式与受管路径。手动修改过配置或通过 ZIP 安装的用户请先备份，按原路径核对 FundRadar 条目，切勿删除其他服务。其他客户端沿用下文升级步骤。

## 通过固定版本脚本安装

Windows x64 或 Linux x86_64 先安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，退出客户端。除上文 WorkBuddy 升级情形，已有安装请先用原来的安装器移除原条目。请先审阅[安装脚本](../tools/install.py)。终端执行远程脚本意味着信任对应版本及其发布者。

```sh
uv run --no-project --python 3.12 https://raw.githubusercontent.com/daojiancha/FundRadar/v0.7.0-beta/tools/install.py codex --on-demand
```

可将 `codex` 替换为 `cursor`、`openclaw`、`workbuddy`、`claude --project .` 或 `vscode --project .`，后两种在目标项目目录执行。重启客户端，按提示允许本地服务。去掉 `--on-demand` 即为虚构演示。加 `--dry-run` 只预览客户端配置变更，首次仍会准备运行环境。

首次安装需访问 GitHub、Python 和 PyPI 下载站。安装器校验运行所需文件的组合 SHA-256，用 uv.lock 构建独立环境，保存在 `~/.fundradar/agents/v0.7.0-beta/`。它不会随下载缓存清理而删除。需要保留底层 Python 解释器。同版本重复安装复用此环境。卸载时在客户端名称前加 `remove`，保留原模式与项目参数，例如

```sh
uv run --no-project --python 3.12 https://raw.githubusercontent.com/daojiancha/FundRadar/v0.7.0-beta/tools/install.py remove codex --on-demand
```

这会保留其他客户端共用的运行环境。确认所有客户端已移除后可自行清理该版本目录。中断后若提示 installing 已存在，确认没有安装进程再清理版本目录中的空 installing 目录。

## 从 ZIP 安装

**准备**　下载 [v0.7.0 Beta 源码](https://github.com/daojiancha/FundRadar/archive/refs/tags/v0.7.0-beta.zip)，完整解压到可信、可写、打算长期保留的位置。首次需要访问 GitHub 和 PyPI。先退出客户端。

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

预计看到 Skill 可用和 11 项工具。若发现 `native child reaping is unavailable`，请确认 OpenClaw 安装包含平台对应的原生可选依赖。保留客户端工具审批策略。

## 读取新增与比较两季

当前共有 11 个只读工具。两种模式分开授权。要获取本机新增公告，先按[监控指南](MONITOR.md)运行采集，再在同一目录用安装菜单的模式 2，或在终端指定已生成的日报目录。要跨季度比较，请用模式 5。下面的命令只查询一次，不修改客户端配置。

```sh
uv run --frozen fundradar-mcp --local .fundradar/studio --query get_new_announcements
uv run --frozen fundradar-mcp --on-demand --ask "基金161725最近两个季度重仓股变化"
uv run --frozen fundradar-mcp --query get_fund_changes --args '{"fund_code":"000011"}'
```

最后一条使用虚构演示。季度查询需要六位基金代码，名称可先通过 search_securities 确认。固定自选和本机快照模式不会为此联网。get_new_announcements 读取最近一期报告，始终核对 as_of、partial 和来源。无法使用历史标记时返回 untracked。

## 按需查询

选择数据模式 **5**，或在终端安装时加 `--on-demand`。这会允许客户端在多轮对话中更换代码。事先无需维护自选清单。启动时不自动采集，默认回看 168 小时。以下命令各自运行一次，不改客户端配置。

```sh
uv run --frozen fundradar-mcp --on-demand --ask "股票 000333 最近七天的公告"
uv run --frozen fundradar-mcp --on-demand --ask "基金 161725 前十大持仓"
uv run --frozen fundradar-mcp --on-demand --ask "基金 161725 关联公司近三天有哪些公告"
uv run --frozen fundradar-mcp --on-demand --pdf --ask "SH.601998 近 72 小时的公告"
```

### 名称与重合度

```sh
uv run --frozen fundradar-mcp --on-demand --ask "美的集团最近七天有哪些公告？"
uv run --frozen fundradar-mcp --on-demand --ask "基金招商中证白酒的持仓"
uv run --frozen fundradar-mcp --on-demand --ask "比较基金510300和510310的重仓股重合度"
uv run --frozen fundradar-mcp --ask "比较基金000011和000022的重仓股重合度"
```

- 演示与按需模式可用 `search_securities(keyword, kind)`。kind 可选 stock、fund、all。支持简称或完整名称，忽略空格、括号、连字符和大小写。请核对 A/C 等份额。唯一精确匹配才会自动代入。遇到 needs_selection 先确认候选；source_unavailable 时请按代码查询。没有匹配时返回 not_found。
- `compare_fund_holdings(fund_codes)` 接收 2 至 5 个不重复的六位基金代码，按两两组合给出结果。共同股票数除以并集数为 Jaccard 相似度。每只共同股票取两只基金各自权重中较小的一个，再求和得到重合权重。虚构例子中两只基金共享乙公司，权重分别为 8% 与 6%，相似度 50%，重合权重 6%。
- 比较只反映同一期末、来源可见的股票明细，按需模式最多每只基金 10 行。报告期不同、缺失或跳过明细对应的指标为 null。检查各基金的 stale 和来源链接。相似度 100% 仅代表样本股票集合相同。归档日报无法还原完整明细，不提供比较。固定联网模式仅用配置内的持仓。
- 单只标的每次一个六位代码，保留前导零。注明股票或基金，支持 SH.、SZ.、F.、ETF 和 LOF。只有 000001 时无法区分股票与基金，应先澄清。参数是简短中文问题，按规则识别类型、持仓或公告和滚动窗口。暂不支持任意历史日期、行情和交易。
- 股票覆盖沪市 6 开头、深市 00 或 30 开头的 A 股。基金可直接按代码尝试查询公开股票持仓，按需模式不限于三家管理人。货币基金、无股票明细、跨市场和无有效快照时可能缺失。持仓股公告指上市公司公告，不含基金自身公告。
- 按代码查询持仓只访问持仓页。公告查询可向交易所发送持仓股代码。一次最多核对 10 个股票条目，约 50 秒预算。进程内最多保留 8 组结果，每组 5 分钟。可用返回的 event_id 在同一会话回查证据。日报读取最近一组公告查询，刚查完持仓时须先查关联公告。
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

第二条命令在临时目录安装并移除六组配置，用 MCP SDK 启动实际进程并核对11 个工具，不会修改个人客户端。若离线演示正常但联网失败，请核对代理、证书、宿主超时和原站状态。Codex 联网配置只列出需要继承的网络环境变量名，不保存代理值。
