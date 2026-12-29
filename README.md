<p align="center"><img src="fundradar/web/radar.svg" width="76" alt="FundRadar"></p>
<h1 align="center">FundRadar · 持仓雷达</h1>
<p align="center"><strong>一条上市公司公告，和我买的基金有什么关系？</strong></p>
<p align="center">v0.2.0 Beta　·　Windows x64 / Linux x86_64　·　MIT</p>
<p align="center"><a href="README.en.md">English</a>　·　<a href="docs/GUIDE.md">使用指南</a>　·　<a href="examples/demo/report.example.md">虚构日报</a>　·　<a href="CHANGELOG.md">版本说明</a></p>
<p align="center"><a href="https://github.com/daojiancha/FundRadar/archive/refs/tags/v0.2.0-beta.zip"><b>下载 v0.2.0 Beta 源码</b></a>　·　<a href="https://github.com/daojiancha/FundRadar/actions/workflows/test.yml">CI</a>　·　<a href="https://github.com/daojiancha/FundRadar/issues/new/choose">Issues</a></p>

FundRadar 把沪深公告与自选股、基金已披露的股票持仓关联起来。在本机查看命中原因、持仓报告期和原文链接。无需注册、券商账号或模型密钥。

## 在 Agent 里使用

下载并解压源码，Windows 双击 **Install-Agent.cmd**，Linux 安装 uv 后运行 `sh Install-Agent.sh`。选择 Codex、Cursor、WorkBuddy、Claude Code 或 VS Code，回车先试虚构数据。重启客户端后问「用 FundRadar 查演示基金 000022 关联的公告，列出原文和报告期」。

[安装、真实数据与卸载](docs/AGENT_SETUP.md) · [六项只读工具的验证范围](docs/VALIDATION.md) · [Agent Skill](skills/fundradar/SKILL.md)

![虚构示例演示。试读日报，输入 000022，查看一条问询公告关联的两只基金](docs/demo.gif)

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

欢迎提交最小虚构样例，特别是错误关联、重复公告和来源变更。优先修复安装与数据质量问题，后续计划比较两期披露、展示多基金重合持股。详见[贡献指南](CONTRIBUTING.md)、[验证记录](docs/VALIDATION.md)和[安全说明](SECURITY.md)。

FundRadar 是独立项目，复用 [Horizon](https://github.com/Thysrael/Horizon) 的 RSS、Ollama 客户端和 Webhook 组件。基金持仓关联、沪深公告采集、PDF 证据处理和本机界面由本项目实现。[MIT 许可证](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md)
