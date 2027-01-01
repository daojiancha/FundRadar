# <img src="fundradar/web/radar.svg" width="34" alt=""> FundRadar · 持仓雷达

**公司发了公告，和我买的基金有什么关系？** FundRadar 用基金披露的历史持仓匹配沪深公告，标明命中原因、报告期和原文出处。

[English](README.en.md) · [22 秒演示](docs/monitor-demo.mp4) · [直接读示例](examples/demo/report.example.md) · [下载 v0.7.0 Beta](https://github.com/daojiancha/FundRadar/releases/tag/v0.7.0-beta)

## 让 Agent 帮你安装

有 [Node.js 22.20+](https://nodejs.org/) 和 Git？在终端运行，按提示选择客户端。

```sh
npx skills add daojiancha/FundRadar --skill fundradar -g
```

重启 Agent，发送下面这句话。

> 用 FundRadar 帮我安装并验证本机环境。请用虚构数据回答「基金 000022 的持仓公司发了什么公告？」并列出报告期和证据缺口。

Agent 需要本机终端权限。首次安装需联网，脚本会准备 uv、Python 3.12 和依赖。示例无需券商账号、模型密钥或预先配置 MCP。**WorkBuddy** 可[下载 Skill ZIP](https://raw.githubusercontent.com/daojiancha/FundRadar/v0.7.0-beta/downloads/FundRadar-skill.zip)，在「技能 → 添加技能 → 上传技能」导入，再发送同一句话。[安装与排查](docs/AGENT_SETUP.md)

[![虚构结果。乙公司在基金二季报中的权重为 6%，问询公告只有标题。点击查看完整日报。](docs/agent-demo.svg)](examples/demo/report.example.md)

## 直接用浏览器

[下载源码 ZIP](https://github.com/daojiancha/FundRadar/archive/refs/tags/v0.7.0-beta.zip) 并解压。Windows x64 双击 `Start-FundRadar.cmd`。Linux x86_64 安装 [uv](https://docs.astral.sh/uv/getting-started/installation/) 后运行 `sh Start-FundRadar.sh`。点击「预览示例」，搜索 `000022`，三条公告会筛成一条。

## 试过示例之后

| 你想做的事 | 发给 Agent 的话 |
|---|---|
| 保存自选 | 用 FundRadar 保存股票 000333 和基金 161725，回看 24 小时，暂不联网。 |
| 查公开披露 | 允许本次联网，帮我查基金 161725 最近两季的前十持仓变化，列出报告期。 |
| 每天看日报 | 请先核对已保存的自选，告诉我每天北京时间 08:00 采集需要哪些权限。 |

保存自选不会启用采集。定时需单独授权并保持本机进程运行。历史持仓可能滞后，结果仅供核对，不构成投资建议。联网会发送相关代码，宿主模型可能接收工具结果或计费。

[国内客户端](docs/CHINA_AGENTS.md) · [网页指南](docs/GUIDE.md) · [组合与监控](docs/MONITOR.md) · [数据边界](docs/DATA_SOURCES.md) · [安全说明](SECURITY.md)

<details>
<summary>命令行、开发与验证</summary>

在源码根目录运行离线演示，首次同步需要联网。

```sh
uv sync --frozen
uv run --offline --frozen fundradar demo --out .fundradar/demo
```

飞书投递须启用配置、设置 `FUNDRADAR_FEISHU_URL` 并显式传入 `--notify`。回执不明时先核对群记录，再按指南操作 `delivery resolve`。

[验证记录](docs/VALIDATION.md) · [CI](https://github.com/daojiancha/FundRadar/actions/workflows/test.yml) · [参与社区](docs/COMMUNITY.md) · [贡献指南](CONTRIBUTING.md) · [版本说明](CHANGELOG.md) · [反馈问题](https://github.com/daojiancha/FundRadar/issues/new/choose)
</details>

由 [@daojiancha](https://github.com/daojiancha) 维护 · [引用](CITATION.cff)。独立项目，复用 [Horizon](https://github.com/Thysrael/Horizon) 的 RSS、Ollama 与 Webhook 组件。源码按 [MITNC-1.0](LICENSE) 提供，含 Anthropic 排除条款。[许可和旧版说明](docs/LICENSING.md) · [第三方声明](THIRD_PARTY_NOTICES.md)
