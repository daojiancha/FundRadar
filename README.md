# <img src="fundradar/web/radar.svg" width="34" alt=""> FundRadar · 持仓雷达

**公司发了公告，和我买的基金有什么关系？** FundRadar 用基金披露的历史持仓匹配沪深公告，列出命中原因、报告期和原文链接。本机试读无需注册、券商账号或模型密钥。

**[下载 v0.6.0 Beta 源码](https://github.com/daojiancha/FundRadar/archive/refs/tags/v0.6.0-beta.zip)**　·　[看 22 秒演示](docs/monitor-demo.mp4)　·　[直接读示例](examples/demo/report.example.md)　·　[国内 Agent 接入](docs/CHINA_AGENTS.md)　·　[English](README.en.md)

[![虚构查询示例。基金 000022 的二季报显示乙公司占净值 6%，因此关联到一条问询公告。只有标题，无法判断正文。点击阅读完整示例。](docs/agent-demo.svg)](examples/demo/report.example.md)

| 想怎么试 | 下载解压后这样做 |
|---|---|
| **在浏览器看日报** | Windows x64 双击 `Start-FundRadar.cmd`，Linux x86_64 安装 [uv](https://docs.astral.sh/uv/getting-started/installation/) 后运行 `sh Start-FundRadar.sh`。点「预览示例」，搜索 `000022`。 |
| **在 Agent 里提问** | Windows 双击 `Install-Agent.cmd`，Linux 运行 `sh Install-Agent.sh`。选择 WorkBuddy 等客户端，回车使用虚构数据。重启后问上图的问题。[其他客户端配置](docs/CHINA_AGENTS.md) |

首次安装需联网。历史披露可能滞后，结果仅供核对。由 [@daojiancha](https://github.com/daojiancha) 维护，源码按 [MITNC-1.0](docs/LICENSING.md) 提供，含 Anthropic 排除条款。

## 在 Agent 里问一句

**一行安装 Skill 和 MCP**　先装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，退出客户端，核对[版本脚本](https://github.com/daojiancha/FundRadar/blob/v0.6.0-beta/tools/install.py)后在终端执行。旧版用户请先查看[升级步骤](docs/AGENT_SETUP.md)。默认虚构演示，以下示例显式允许按需联网查询公开站点。

```sh
uv run --no-project --python 3.12 https://raw.githubusercontent.com/daojiancha/FundRadar/v0.6.0-beta/tools/install.py codex --on-demand
```

把 `codex` 换成 `workbuddy`、`openclaw`、`cursor`、`claude --project .` 或 `vscode --project .`。重启客户端后提问。去掉 `--on-demand` 可用虚构数据验证。

**使用安装菜单**

1. 下载上方源码并完整解压。Windows 双击 **Install-Agent.cmd**，Linux 安装 [uv](https://docs.astral.sh/uv/getting-started/installation/) 后运行 `sh Install-Agent.sh`。
2. 选择 Codex、Cursor、WorkBuddy、Claude Code、VS Code 或 OpenClaw。回车使用虚构演示，选 **5** 可在对话中切换沪深 A 股和基金代码。
3. 重启客户端，允许 FundRadar 的只读工具，在新对话中试问。

| 想核对什么 | 可以这样问 |
|---|---|
| 虚构演示 | 基金 000022 的持仓公司发了什么公告？ |
| 名称查询 · 按需联网 | 美的集团最近七天有哪些公告？ |
| 份额确认 · 按需联网 | 基金招商中证白酒有哪些份额？请用 search_securities 查“招商中证白酒”。 |
| 重仓对比 · 按需联网 | 比较基金 510300 和 510310 的重仓股重合度。 |
| 股票公告 · 按需联网 | 股票 000333 最近七天有哪些公告？请附原文。 |
| 历史持仓 · 按需联网 | 基金 161725 的前十大持仓和报告期是什么？ |
| 间接关联 · 按需联网 | 基金 161725 持仓股最近三天有哪些公告？ |

只想试一次？在源码目录运行 `uv run --frozen fundradar-mcp --ask "基金 000022 的持仓公司发了什么公告？"`。图中是这次虚构查询的结果示意。安装完成后演示无需网络。

按名称查询时，只有唯一精确匹配才会自动查询。多只基金可用 2 至 5 个代码比较同一期末的可见持仓。沪深公告来自交易所，基金按公开持仓表核对，仅关联其中可验证的沪深 A 股。无可核对数据时会标明缺失。宿主可能将查询结果发给模型并计费。

[安装与卸载](docs/AGENT_SETUP.md) · [验证范围](docs/VALIDATION.md) · [Agent Skill](skills/fundradar/SKILL.md) · [来源边界](docs/DATA_SOURCES.md)

<details>
<summary>查看本机日报界面演示</summary>

![试读虚构日报，输入 000022，查看一条问询公告关联的两只基金](docs/demo.gif)

</details>

## 日报还能查什么

| 想知道什么 | 在哪里查 |
|---|---|
| 最近两季，哪些股票进入或退出前十？ | 问 Agent「基金 161725 最近两个季度重仓股变化」，或在网页基金行点击「两季变化」 |
| 今天新看到哪些公告？ | 在日报勾选「仅看新增」，或用本机模式的 `get_new_announcements` |
| 能否保存多套自选并每天监控？ | 将代码存为本机组合，载入一组后保存配置，再确认定时计划。可保持服务运行或使用 `fundradar monitor` |

[组合与监控指南](docs/MONITOR.md) · [使用指南](docs/GUIDE.md)

## 第一次运行

完整解压源码 ZIP 到个人可写目录。首次安装需要联网访问 GitHub、PyPI 和 Python 运行时下载源。两个入口都使用 Python 3.12，在项目内创建独立环境并打开本机浏览器。

| 官方支持范围 | 启动方式 |
|---|---|
| Windows 10/11 x64 | 双击 `Start-FundRadar.cmd`。需要系统自带的 curl、tar 和 Windows PowerShell。已通过 Windows Server 2025 自动启动检查 |
| Linux x86_64 | 安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，在项目目录执行 `sh Start-FundRadar.sh` |

只提供源码。请核对文件来源，遵循系统安全提示。窗口会显示 `127.0.0.1` 地址。关闭标签页后服务仍在运行，点页脚「退出服务」或在启动窗口按 Ctrl+C 停止。

### 先试一份虚构日报

1. 点「试读日报」或「预览示例」。安装完成后可断网体验。
2. 输入 `000022`。3 条公告筛选为 1 条。乙公司没有加入自选，但两只基金都曾披露持有它。
3. 查看两行关联理由。8% 和 6% 分别是两只基金在报告期末的权重，不能相加为个人仓位。清空搜索可对照甲公司的原预告与更正。

### 再查真实公告

保留「本地规则」，移除不需要的初始示例。添加沪深股票，或选对管理人后输入基金代码。选择近 7 天，按需开启 PDF，点「保存并生成」。查询会向相应站点发送证券或基金代码。

在「我的日报」查看 [历史记录](docs/history.png) 或导出整期 Markdown 和 JSON。请先看来源状态，区分窗口内无公告、来源不可用和部分未覆盖。下载整期会包含筛选隐藏的内容。

## 覆盖与限制

- **基金**　尝试同步易方达、华夏和博时的部分基金前十大股票。支持有权使用的本地 CSV。历史披露可能已过期，未列出的股票也可能仍被持有。
- **公告**　页面最多添加 20 只股票、5 只基金。每个市场最多自动查询 20 只股票，自选优先。沪市按入库时间筛选，深市按公告时间筛选。
- **正文**　每次最多尝试 5 份 PDF，每份最多 8 MB，读取前 5 页。中信银行与中国银行可选官网交叉核对。缺正文时只列标题和核对提示。详情见[来源说明](docs/DATA_SOURCES.md)。
- **隐私**　配置和历史默认在 `.fundradar/studio`。请在可信单用户电脑使用，不要暴露端口、上传工作目录或转发无权分享的内容。仅供信息核对，不构成投资建议。

## 可选功能

[DeepSeek、通义千问、Ollama](docs/deepseek.png) 可辅助选择原文证据句。云端调用须授权，可能计费。扫描件 OCR、[定时生成和飞书通知](docs/schedule.png) 默认关闭。定时仅在服务运行时使用本地规则，不会调用付费模型。

命令行使用飞书需同时启用配置、设置 `FUNDRADAR_FEISHU_URL` 并传入 `--notify`。投递结果不明时请核对群记录，再按[使用指南](docs/GUIDE.md)操作 `delivery resolve`。

无桌面环境可用命令行运行离线样例。在项目根目录执行以下命令，首次同步需联网。

```sh
uv sync --frozen
uv run --offline --frozen fundradar demo --out .fundradar/demo
```

## 参与开发

[参与社区](docs/COMMUNITY.md)　·　[引用项目](CITATION.cff)　·　[反馈 Agent 兼容性](https://github.com/daojiancha/FundRadar/issues/new?template=agent.md) · [CI](https://github.com/daojiancha/FundRadar/actions/workflows/test.yml) · [版本说明](CHANGELOG.md)

> **许可变更**　v0.6.0 Beta 起采用 [MITNC-1.0](LICENSE)，源码可见。第 2 条排除 Anthropic, PBC 等主体，未被排除的用户可依条款商用。此前按 MIT 发布的版本保留原许可。[独立用户的工具选择与使用边界](docs/LICENSING.md)

欢迎提交最小虚构样例，特别是错误关联、重复公告和来源变更。优先修复安装与数据质量问题。详见[贡献指南](CONTRIBUTING.md)、[验证记录](docs/VALIDATION.md)和[安全说明](SECURITY.md)。

FundRadar 是独立项目，复用 [Horizon](https://github.com/Thysrael/Horizon) 的 RSS、Ollama 客户端和 Webhook 组件。基金持仓关联、沪深公告采集、PDF 证据处理和本机界面由本项目实现。[MITNC-1.0 许可证](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md)
