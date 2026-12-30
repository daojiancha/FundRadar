# <img src="fundradar/web/radar.svg" width="34" alt=""> FundRadar

**Which company announcements relate to the funds I follow?** Match Shanghai and Shenzhen disclosures to your watchlist and historical fund holdings. Check the reporting date, the reason for each match and the original source. The local demo needs no API key or brokerage account.

**[Download v0.6.0 Beta source](https://github.com/daojiancha/FundRadar/archive/refs/tags/v0.6.0-beta.zip)** · [Watch 22 seconds](docs/monitor-demo.mp4) · [Read a sample](examples/demo/report.example.md) · [Agent setup](docs/AGENT_SETUP.md) · [中文](README.md)

[![Chinese demo. A fictional fund disclosed a 6% position in company B at quarter end. Its new inquiry notice is a title-only match.](docs/agent-demo.svg)](examples/demo/report.example.md)

In this fictional example, fund 000022 held a 6% position in company B at quarter end. That explains why an inquiry notice appears in the report. The title alone tells us nothing about the contents of the inquiry or the fund’s current position.

| Try it | Windows x64 | Linux x86_64 with [uv](https://docs.astral.sh/uv/getting-started/installation/) |
|---|---|---|
| Read a local report | `Start-FundRadar.cmd` | `sh Start-FundRadar.sh` |
| Install the Skill and MCP server | `Install-Agent.cmd` | `sh Install-Agent.sh` |

Extract the ZIP first. Initial setup requires internet access. Maintained by [@daojiancha](https://github.com/daojiancha). Source available under [MITNC-1.0](docs/LICENSING.md) with an Anthropic exclusion.

## Use in an agent

With [uv](https://docs.astral.sh/uv/getting-started/installation/) installed, close your client and review the [tagged installer](tools/install.py). Remove an older entry with its original installer. Unmodified, script-managed WorkBuddy v0.5.0 and v0.5.1 installations can also upgrade with the same options. This example enables public network queries. Omit `--on-demand` for the fictional demo.

```sh
uv run --no-project --python 3.12 https://raw.githubusercontent.com/daojiancha/FundRadar/v0.6.0-beta/tools/install.py codex --on-demand
```

Replace `codex` with `workbuddy`, `openclaw`, `cursor`, `claude --project .` or `vscode --project .`. Restart the client. Try “美的集团最近七天有哪些公告？” or “比较基金510300和510310的重仓股重合度”. Partial names return candidates. The comparison covers visible same-period positions across two to five funds. Missing or inconsistent data yields null metrics.

Using the menu instead? Select mode **5** to change codes between questions. Try `uv run --frozen fundradar-mcp --on-demand --ask "基金 161725 的持仓股最近三天有哪些公告？"` from the source directory. One Chinese question can specify one six-digit fund or mainland Shanghai/Shenzhen A-share code. Fund coverage depends on a verifiable public holdings table. The default is an offline fictional demo.


Extract the source and launch **Install-Agent.cmd** on Windows or `sh Install-Agent.sh` with uv on Linux. Select Codex, Cursor, WorkBuddy, Claude Code, VS Code or OpenClaw, then press Enter for fictional data. Restart and ask “Use FundRadar to find announcements linked to demo fund 000022 and cite the disclosures.” See the [installation guide](docs/AGENT_SETUP.md) for data access, uninstall steps and verification scope. Your agent may send tool results to a hosted model.

![Filter a fictional report by fund 000022 to see an inquiry involving two funds](docs/demo.gif)

## Monitoring

Save up to 20 local watchlists. Load one, save your configuration and confirm a daily schedule in the UI. Keep the local server running or start `uv run --frozen fundradar monitor` from the source tree. Use `monitor --once` with an OS scheduler to check for a due run. The latest report labels first-seen announcements per configuration. In local mode, ask for `get_new_announcements`. In on-demand mode, ask “基金 161725 最近两个季度重仓股变化” to compare the latest two consecutive top-ten disclosures. A change in membership cannot establish a trade.

[Monitoring guide in Chinese](docs/MONITOR.md) · [More Chinese clients](docs/CHINA_AGENTS.md)

## Start from source

Extract the entire archive into a private writable directory. First launch downloads dependencies, including a pinned Horizon revision. Both launchers use Python 3.12 in an isolated environment.

- **Windows 10/11 x64** — Double-click `Start-FundRadar.cmd`. Windows PowerShell, curl and tar are required. The automated launch check passed on Windows Server 2025.
- **Linux x86_64** — Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run `sh Start-FundRadar.sh` in the project root.

Keep the terminal open. Use the displayed loopback address if your browser does not open automatically. Click 退出服务 or press Ctrl+C to stop. Only these two source paths are supported.

## Try it offline

Click 试读日报 or 预览示例. Enter `000022` in the search field. Just one notice remains. Its issuer is absent from the direct watchlist but appears in two fictional fund disclosures. The reported 8% and 6% refer to different funds. They cannot be added together to estimate your exposure. Clear the filter to see an original notice and its correction.

For a headless demo, install uv and run these commands from the project root. The initial sync requires network access.

```sh
uv sync --frozen
uv run --offline --frozen fundradar demo --out .fundradar/demo
```

## Using live sources

Remove any unwanted sample codes. Select a stock or a fund manager and enter a code. Choose a lookback window, optionally enable PDF extraction and click 保存并生成. Live queries reveal the requested codes to the corresponding providers. Only use sources you have permission to access.

- The UI accepts up to 20 stocks and 5 funds. It supports selected top-ten equity disclosures from E Fund, ChinaAMC and Bosera. Holdings can be stale. Missing positions do not prove zero exposure.
- Automatic queries cover up to 20 stocks per exchange. Check coverage warnings before interpreting an empty report. Each run tries up to five PDFs, reading at most the first five pages of each. Some announcements have titles only.
- Reports and settings default to `.fundradar/studio`. Exports include the entire report, even when filtered. Keep your data and loopback port private. This tool is for reviewing information and does not provide investment advice.

## Optional features

OCR, DeepSeek, Qwen, Ollama, scheduling, Feishu and self-built Docker images are experimental. Cloud models require consent and may incur charges. Scheduled runs use local rules while the app is running. They never invoke paid models. A message preview uses fictional data.

CLI delivery requires an enabled Feishu configuration, `FUNDRADAR_FEISHU_URL` and `--notify`. Check the group before using `delivery resolve` for unresolved receipts. See the [detailed guide in Chinese](docs/GUIDE.md).

## Project

FundRadar uses [Horizon](https://github.com/Thysrael/Horizon) components for RSS, the local Ollama client and webhooks. This independent project implements Chinese filings, historical holdings matching, PDF evidence and the local UI.

[Sample report](examples/demo/report.example.md) · [Source terms](docs/DATA_SOURCES.md) · [Validation](docs/VALIDATION.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

> **License change.** Starting with v0.6.0 Beta, FundRadar is source available under [MITNC-1.0](LICENSE). Section 2 excludes Anthropic, PBC and related parties as defined there. Eligible users may use it commercially under the terms. Earlier MIT releases keep their original terms. [Tool choice and licensing](docs/LICENSING.md)

[Community](docs/COMMUNITY.md) · [Cite FundRadar](CITATION.cff) · [Report an agent issue](https://github.com/daojiancha/FundRadar/issues/new?template=agent.md) · [CI](https://github.com/daojiancha/FundRadar/actions/workflows/test.yml)
