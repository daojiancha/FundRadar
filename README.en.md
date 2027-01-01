# <img src="fundradar/web/radar.svg" width="34" alt=""> FundRadar

**Which announcements relate to my funds?** FundRadar links Shanghai and Shenzhen company disclosures to historical fund holdings. Check why each notice matched, the reporting period and the available evidence.

[中文](README.md) · [22-second demo](docs/monitor-demo.mp4) · [Sample](examples/demo/report.example.md) · [v0.7.0 Beta](https://github.com/daojiancha/FundRadar/releases/tag/v0.7.0-beta)

## Start with an Agent

Use Git and [Node.js 22.20+](https://nodejs.org/) on Windows x64 or Linux x86_64. Choose your client when prompted.

```sh
npx skills add daojiancha/FundRadar --skill fundradar -g
```

Restart your Agent and ask it the following.

> Use FundRadar to install and verify the local runtime. Run the fictional query “基金 000022 的持仓公司发了什么公告？” and explain the reporting date and missing evidence.

This requires shell access and initial downloads. The helper prepares uv, Python 3.12 and dependencies. No preconfigured MCP server or model key is needed for the sample. WorkBuddy users can [import the Skill ZIP](https://raw.githubusercontent.com/daojiancha/FundRadar/v0.7.0-beta/downloads/FundRadar-skill.zip) and use the same prompt. [Setup details](docs/AGENT_SETUP.md) · [Chinese clients](docs/CHINA_AGENTS.md)

[![A fictional title-only notice related to a 6% quarter-end holding](docs/agent-demo.svg)](examples/demo/report.example.md)

## Use a browser

Extract the [source ZIP](https://github.com/daojiancha/FundRadar/archive/refs/tags/v0.7.0-beta.zip). On Windows run `Start-FundRadar.cmd`. On Linux install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run `sh Start-FundRadar.sh`. Click 预览示例 and search for 000022. Only one of three fictional notices should remain.

Saved watchlists and network access are separate choices. Scheduled jobs require a running local process. Historical holdings may be stale. Host models may receive tool outputs and charge for usage. This software provides no investment advice.

[Monitoring](docs/MONITOR.md) · [Sources](docs/DATA_SOURCES.md) · [Validation](docs/VALIDATION.md) · [Security](SECURITY.md) · [Community](docs/COMMUNITY.md)

<details>
<summary>Developer commands</summary>

From the source tree, run `uv sync --frozen` then `uv run --offline --frozen fundradar demo --out .fundradar/demo`. Feishu delivery requires configuration, `FUNDRADAR_FEISHU_URL` and `--notify`. Verify uncertain deliveries before using `delivery resolve`. [Guide](docs/GUIDE.md) · [Contributing](CONTRIBUTING.md)
</details>

Maintained by [@daojiancha](https://github.com/daojiancha) · [Cite](CITATION.cff). Built with [Horizon](https://github.com/Thysrael/Horizon) components. Source available under [MITNC-1.0](LICENSE), with an Anthropic exclusion. [Licensing](docs/LICENSING.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)
