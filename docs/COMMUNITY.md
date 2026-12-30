# 参与 FundRadar · Community

[daojiancha](https://github.com/daojiancha) 维护 FundRadar。想验证一条公司公告为什么出现在某只基金的日报里？可以先试读下面这份虚构样本。

## 三分钟试读

1. 从 [Releases](https://github.com/daojiancha/FundRadar/releases/tag/v0.6.0-beta) 下载源码并解压。Windows x64 双击 `Start-FundRadar.cmd`。Linux x86_64 安装 uv 后运行 `sh Start-FundRadar.sh`。首次安装需要网络。
2. 选「预览示例」，搜索 `000022`。应只看到一条乙公司的问询公告。检查报告期和原文状态。样本是虚构的，只有标题，没有正文与页码。
3. 回到配置页，点「试读两季变化」。确认演示基金 000011 连续两季在列的股票从 6.50% 变为 8.00%，差值为 1.50 个百分点。进入和退出名单的股票应显示空缺。

[观看演示](monitor-demo.mp4) · [Agent 安装](AGENT_SETUP.md) · [监控指南](MONITOR.md)

## 反馈和贡献

| 你遇到的问题 | 最有用的反馈 |
|---|---|
| 安装失败或 Agent 找不到工具 | [兼容性反馈](https://github.com/daojiancha/FundRadar/issues/new?template=agent.md)，附系统、客户端版本、模式与脱敏错误 |
| 日期、归属或去重异常 | [来源问题](https://github.com/daojiancha/FundRadar/issues/new?template=source.md)，附虚构代码、窗口和预期结果 |
| 其他可复现问题 | [缺陷报告](https://github.com/daojiancha/FundRadar/issues/new?template=bug.md)，附最短复现步骤 |

欢迎从[贡献指南](../CONTRIBUTING.md)中的离线测试开始。请勿提交真实持仓、密钥、原始公告、私人日报或完整日志。敏感问题请按[安全说明](../SECURITY.md)处理。

## 可引用的简介

> FundRadar 持仓雷达把沪深上市公司公告与基金披露的历史持仓关联起来。打开日报，就能看到命中原因、报告期和可核对的原文。支持本机自选组合、每日新增提醒和两季前十持仓比较，也可接入支持 MCP 的 Agent。历史披露可能滞后，仅供信息核对。

分享时请注明 [项目主页](https://github.com/daojiancha/FundRadar)、版本和演示数据性质。v0.6.0 Beta 使用 [MITNC-1.0](LICENSING.md)，源码可见，第 2 条排除 Anthropic 等主体。作者和引用信息见 [CITATION.cff](../CITATION.cff)。

## Try it and contribute

FundRadar links Shanghai and Shenzhen company announcements to disclosed fund holdings. Each match explains the relationship, the reporting period and where to check the source. Run it locally or query it through 11 read-only MCP tools. Historical holdings can lag. The software provides no investment recommendations.

Open the [fictional report](../examples/demo/report.example.md) and look for fund 000022. One notice should match through an indirect holding. The source only supplies a title. If your result differs, [report the steps](https://github.com/daojiancha/FundRadar/issues/new/choose) using fictional identifiers and a redacted error. For third-party clients, distinguish a successful connection from a verified model call.

Maintained by [daojiancha](https://github.com/daojiancha). Source available under [MITNC-1.0](../LICENSE), with the Anthropic exclusion in Section 2. See [licensing and citation](LICENSING.md) before redistributing.

## 分享到抖音和小红书

**抖音短视频**　建议题目「没加自选，为什么日报里有它？」。开场展示虚构的乙公司问询函，接着在示例里搜索 000022，展示报告期末和 6% 的历史权重，最后点出证据只有标题。结束时请观众试着找到报告期和披露日。用大字标注「虚构演示」，不展示个人账户和真实持仓。

**小红书图文**　建议题目「基金日报里的公告从哪来？」。依次展示问题、搜索过程、持仓出处、证据缺口和试读方法。正文可写「我做了个本机小工具，把基金披露的持仓表和公告放在一起看。示例里，乙公司没在自选列表，却出现在 000022 的二季报里。那是当时的持仓，今天是否还持有要等更新的披露。你看公告时，先找报告期还是公告日期？」

分享前检查平台对财经内容、创作者资质、站外引流和 AI 生成内容标识的现行要求。仅演示软件与虚构数据，避免个股推荐和收益承诺。项目名称为 FundRadar 持仓雷达，作者为 daojiancha。请按[许可说明](LICENSING.md)准确标注版本，准备分发技能时先看[国内 Agent 指南](CHINA_AGENTS.md)。
