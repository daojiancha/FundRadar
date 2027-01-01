# FundRadar 版本说明

## v0.7.0 Beta · 让 Agent 完成首次安装

- 从 GitHub 获取 [Skill](skills/fundradar/SKILL.md)，明确要求安装后，助手可自动准备 Python 3.12 和依赖，运行 000022 虚构自检。可使用随包脚本直接查询，MCP 可选。
- 新增本机自选预览与首次保存、计划状态、单独授权的每日联网查询和暂停。已有不同配置会保留。定时需运行网页或监控进程。
- 新增仅管理 MCP 的连接方式，保护 Skills CLI 共用目录。原版单行安装的 WorkBuddy v0.5.0、v0.5.1 和 v0.6.0 支持按原参数升级。
- [上手指南](docs/AGENT_SETUP.md) · [直接下载根目录版 Skill](https://raw.githubusercontent.com/daojiancha/FundRadar/v0.7.0-beta/downloads/FundRadar-skill.zip)。使用通用 Skills CLI，未发布独立 npm 包。

## v0.6.0 Beta · 许可、署名与社区

- 自本版起采用 [MITNC-1.0](LICENSE)，标识为 LicenseRef-MITNC-1.0。源码可见。第 2 条排除 Anthropic, PBC 等主体，并规定传递限制。v0.5.1 及更早 MIT 副本和第三方许可保持不变。[许可迁移说明](docs/LICENSING.md)
- 添加维护者 [daojiancha](https://github.com/daojiancha) 署名、[引用文件](CITATION.cff)、[中英文社区指南](docs/COMMUNITY.md)和 Agent 反馈模板。贡献者保留版权。
- 独立 Skill 包、六种客户端安装和 Python 包附完整许可证。安装器在冲突时停止，写入失败时回滚已改动的文件。受管 WorkBuddy v0.5.0 和 v0.5.1 可使用相同参数升级。

## v0.5.1 Beta · WorkBuddy 安装修复

- 安装器显式声明 stdio，兼容 WorkBuddy 首次连接自动补充的传输类型。原生客户端连接后可以重复安装和卸载。
- 仅对原始 v0.5.0 单行安装的 WorkBuddy 配置提供同参数升级。自定义命令、参数、其他字段或修改过的 Skill 仍会拒绝覆盖。

## v0.5.0 Beta · 自选组合、每日监控与两季重仓变化

- 网页可在本机保存 20 套组合。通用基金按六位代码从天天基金核验完整沪深前十表。新增本机定时命令和仅看新增筛选。
- 新增两个只读工具 get_fund_changes 与 get_new_announcements。通过新浪财经核对相邻两季的前十名单和权重变化。缺失数据不推算交易行为。
- [演示视频](docs/monitor-demo.mp4)与[操作指南](docs/MONITOR.md)。旧版 Agent 请先用旧安装器移除再安装。升级首次监控会将当前窗口内命中标为首次记录，已有飞书回执仍按原账本去重。
- 开发目录附离线订单模拟，未接入真实支付。

## v0.4.0 Beta · 按名称查询与多基金比较

- 新增[单行安装](docs/AGENT_SETUP.md)和固定版本运行环境。原有菜单继续可用。升级先用旧版安装器卸载旧条目。
- 只读 MCP 工具增至 9 个。search_securities 提供沪深股票简称与基金名称候选。ask_fundradar 可处理唯一匹配和多基金比较。
- compare_fund_holdings 比较 2 至 5 只基金同一期末可核对的股票，列出共同持仓、集合相似度和重合权重。缺失或口径不一致时不计算对应指标。
- 更新技能元数据和使用示例。SkillHub、ClawHub 已做本地预检，未提交上架。WorkBuddy 沿用随包 CLI 验证范围。

## v0.3.0 Beta · 在对话中切换股票与基金代码

- [安装菜单](docs/AGENT_SETUP.md)新增 OpenClaw 和模式 5。原有的演示、本机日报及固定自选模式保留各自的数据权限。
- 新增第七个只读工具 `ask_fundradar` 和命令行 `--ask`。输入带六位代码的中文问题，核对股票公告、基金持仓和持仓股公告。按需模式支持最近 1 至 168 小时。
- 按需查询使用天天基金公开持仓页，保留报告期、来源和观察时间。资金品种或页面无法校验时标明缺失。原有基金管理人来源仍可在固定自选模式使用。
- 新增[原生客户端复测脚本](tools/check_native.py)和[首页演示](docs/agent-demo.svg)。WorkBuddy 已验证原生桌面启动及随包 CLI 连接，登录后的聊天仍待验证。
- 从旧版迁移时请先用旧安装器卸载，再从新目录安装。两版配置和 Skill 存在差异，安装器会拒绝覆盖。

## v0.2.0 Beta · 在 Agent 内核对公告

- 新增本机 stdio MCP、六项只读查询和 [FundRadar Skill](skills/fundradar/SKILL.md)。默认使用虚构数据，可显式选择已有日报或固定自选范围联网采集。
- [安装菜单](docs/AGENT_SETUP.md)支持 Codex、Cursor、WorkBuddy、Claude Code、VS Code。安装前检查同名配置，支持预览和卸载。保留原本的本机界面和命令行。
- 联网结果按进程复用五分钟。来源失败、未覆盖股票、缺失基金、仅标题和截断可区分。工具不能设置网络地址、读取任意文件、调用模型、交易或推送。
- 仍支持 Windows x64 和 Linux x86_64。客户端自身的系统要求和使用费用另计。见[验证范围](docs/VALIDATION.md)。

## v0.1.0 Beta · 首个公开测试版

**一份能解释关联原因的公告日报。** 输入沪深自选股或支持的基金代码，通过证券代码、历史报告期和公开披露找到相关公告。安装完成后可以直接试读虚构日报，无需模型密钥。

### 本版提供

- 自选股直接命中、基金历史持仓间接命中，同一公告列出多条关联理由。
- 区分更正、重复、仅标题和来源不完整。可提取文字 PDF、回查原文页码，按日期翻阅并导出整期 Markdown 或 JSON。
- 可选本机 OCR、模型辅助选句、服务内定时生成及飞书简报。默认使用本地规则，定时和推送默认关闭。

### 安装与已知限制

官方仅支持 Windows x64 和 Linux x86_64 源码启动。解压后在 Windows 双击 `Start-FundRadar.cmd`，Linux 安装 uv 后运行 `sh Start-FundRadar.sh`。首次安装需联网。Windows Server 2025 已通过首次启动、缓存复启和损坏文件拒绝测试。Windows 10/11 桌面交互未做人工实测。没有发布预编译程序或容器镜像。

基金自动同步限部分产品的历史前十大股票。沪市附件可能不可用。历史权重不能代表实时仓位，模型选句与 OCR 均需人工核对。真实数据受来源条款约束。

[使用指南](docs/GUIDE.md) · [验证范围](docs/VALIDATION.md) · [反馈规范](CONTRIBUTING.md)
