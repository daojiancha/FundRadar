# FundRadar v0.7.0 Beta 验证记录

- 使用 Node 24 和 Python 3.12。两平台的 `tools/check_install.py` 在独立用户目录验证固定安装器、损坏文件拦截、样本查询、环境复用、自选配置、定时保存与暂停，以及只写 MCP 的连接和断开。CI 从当前提交生成源码包，无需等待公开标签。
- `tools/check_agent.py` 通过 MCP SDK 实际调用六种生成配置的 11 个只读工具。该检查不代表逐一登录桌面客户端或验证云模型输出。虚构演示不会验证公开来源的实时可用性。
- `python tools/package_skill.py` 生成包含 scripts/setup.mjs 的两种 ZIP，根目录版与 downloads/FundRadar-skill.zip 一致。前一版的双文件上传包不提供本版自动安装能力。WorkBuddy 手动上传后请核实脚本保留情况。
- [本版 CI](https://github.com/daojiancha/FundRadar/actions/workflows/test.yml) · [首次安装与验收](AGENT_SETUP.md)。以下为历史版本验证范围。

## FundRadar v0.6.0 Beta 验证记录

本版重点验证分发和升级。测试用冻结版模板摘要校验 MITNC-1.0，仅允许替换版权行。六种客户端的 SDK 检查同时验证许可证写入及卸载。单行安装检查将安装后的 LICENSE 与归档逐字比对，覆盖重复安装、移除和运行环境复用。另有冲突保护、写入失败回滚和旧版 WorkBuddy 升级测试。

按[贡献指南](../CONTRIBUTING.md)运行测试后，可执行 `python tools/package_skill.py` 生成独立 Skill ZIP。用 `uv build --wheel` 构建 Python 包。核对许可证标识、完整文本与第三方声明。原生客户端、公开数据和市场预检的历史实测范围如下，历史记录仅对应当时版本。

## v0.5.1 Beta 验证记录

在 Linux 上，WorkBuddy 5.11.8 的随包 CLI 连接 v0.5.0 后自动增加 type=stdio，旧版移除操作因配置不一致而中止。修复版安装时显式声明该字段。使用独立目录连接同一客户端后，重装与移除的只读预览均通过。实际移除、受管路径升级、旧条目有无 type 字段、拒绝修改用户自定义项由隔离测试验证。未登录桌面对话。

## v0.5.0 Beta 验证记录

2026-12-30 在 Linux 隔离环境验证。以下仅是测试时的公开来源样本。

- Codex App Server 实际调用两季查询。基金 161725 的 2026-06-30 与 2026-09-30 前十名单中，9 只均在，1 只进入，1 只退出。SH.600519 权重从 17.28% 到 18.54%，差 1.26 个百分点。
- 组合包含 SZ.000333 和 F.161725，回看 168 小时。首次来源不全命中 2 条，随后完整采集命中 4 条、其中新增 2 条。第三次由 monitor --once 到期执行，命中 4 条、新增 0 条，部分深市来源失败并标记 partial。重复执行未再次采集。Codex 本机模式读取到新增 0 条。未发送飞书消息。
- 六种生成配置分别由 MCP SDK 调用 11 个工具。WorkBuddy 随包 CLI 连接成功，未登录桌面。OpenClaw 识别 11 个工具，并由本地模拟模型调用季度比较。SkillHub 和 ClawHub 通过 dry-run，未提交审核。
- 隔离浏览器检查组合保存、载入、重启后读取、删除、季度示例、日报筛选和 390 像素宽度布局。命令行可按[操作指南](MONITOR.md)复测。

## v0.4.0 Beta 历史记录

2026-12-30 在隔离的 Linux x86_64 环境实测。真实来源的计数仅描述这次抽样。

- Codex App Server 识别 Skill 和 9 个工具。直接按名查询美的集团近七天公告得到 2 条，回查首条为标题证据。招商中证白酒指数(LOF)A 匹配 161725 并取得 10 条持仓，简称得到 3 个候选。未使用付费推理。
- 基金 510300 和 510310 在 2026-09-30 的可见前十大股票均相同，Jaccard 为 100%，重合权重为 22.51%。不可外推至全部持仓。
- WorkBuddy 随包 CLI 返回 Connected，未登录桌面。OpenClaw 识别技能及 9 个工具，并通过本机模拟模型调用 ask_fundradar 完成虚构比较。六种生成配置均通过 SDK 实际调用 9 个工具。
- SkillHub 和 ClawHub CLI 对技能目录的 dry-run 均通过，不代表已发布或通过平台审核。
- 在 Git 检出目录运行 `python -I tools/check_install.py` 可验证 HEAD 运行文件摘要、隔离安装、重复安装、服务启动与移除。需 Python 3.12 和 uv。两个系统的 CI 用本地归档验证安装过程。

## v0.3.0 Beta 历史记录

## 客户端实测

2026-12-29 在隔离的 Linux x86_64 环境测试。没有使用个人账户或外部付费模型。以下结果仅对应所列版本、配置和样例。

| 客户端 | 实测结果 | 边界 |
|---|---|---|
| WorkBuddy 5.11.8.45417984 | 官网 Linux x64 deb 按官方 SHA-256 校验后启动至登录页。将随包 codebuddy-lite-wb.mjs 的 CODEBUDDY_CONFIG_DIR 指向安装器生成的 .workbuddy 目录，mcp get fundradar 返回 Connected。另用仅记录方法名与工具名的测试转发器确认 initialize、tools/list 和全部七个工具 | 随包 CLI 单独运行时默认目录不同。未登录桌面版，未验证其自动加载技能、模型选工具或对话回答 |
| OpenClaw 2026.12.23，Node 24.24.0 | 原生 mcp probe 返回 7 项工具，skills info 返回 eligible。另用 openclaw agent --local 与本机测试端点，依次触发 tool_search 和 dispatch_action，实际调用 ask_fundradar，收到 SZ.000002 和 6.00% | 测试端点按脚本选择工具，未评估真实模型理解能力。安装 OpenClaw 时需保留平台原生依赖 |
| Codex CLI 0.172.0-alpha.2 | App Server 同一按需会话连续查询基金 161725 和股票 000333，按 event_id 回查美的集团 PDF 第 1 页 | 直接调用 MCP，未发起模型推理 |
| Claude Code、Cursor、VS Code | 按配置启动 stdio 进程并使用 MCP Python SDK 逐项调用 | 本版未用这三款原生客户端测试 |

## 复测

先按[安装指南](AGENT_SETUP.md)安装 uv。以下首条命令在临时目录内安装和卸载六种配置，验证每个客户端配置下的 11 个工具、虚构数据和非法参数拒绝。后两条为可选检查，要求已安装对应的可信客户端，并将其可执行程序和兼容的 node 加入 PATH。WorkBuddy 示例路径请按官方安装目录调整。检查程序建立临时用户目录，第三方客户端仍可能按自身策略请求网络。

```sh
uv run --frozen python -I tools/check_agent.py
uv run --frozen python -I tools/check_native.py --openclaw
uv run --frozen python -I tools/check_native.py --workbuddy-cli /opt/WorkBuddy/resources/app.asar.unpacked/cli/dist/codebuddy-lite-wb.mjs
```

[GitHub Actions](https://github.com/daojiancha/FundRadar/actions/workflows/test.yml) 在 Windows 和 Linux 启动应用、运行菜单和协议测试。Linux 同时执行 pytest、Ruff、样例校验和离线演示。容器构建手动触发。原生客户端和真实来源抽样独立于 CI。

## v0.2.0 Beta 历史记录

- Linux 隔离目录下用 Codex CLI 0.172.0-alpha.2 的 App Server 发现技能并直接调用全部六个 MCP 工具。未发起付费模型对话。Claude Code 2.1.63 的 `claude mcp list` 检查显示已连接。
- 2026-12-29 北京时间，用 Codex 查询 SH.601998 与 SZ.000333 过去 168 小时的公开公告，返回 3 条，含深市公告 PDF 第 1 页的文本证据。另一次查询 F.050001 获得 2026-09-30 期末前十持仓和 13 条关联公告，时间限制内仅覆盖 8 只股票。计数为单次抽样，不能据此推断长期覆盖率。
- 五种配置均由 MCP Python SDK 通过子进程验证。Cursor、VS Code、WorkBuddy 未做原生客户端操作，不能据此推断客户端会自动启用技能。客户端认证、模型路由、权限弹窗、商店上架及付费功能不在该测试范围。
- [GitHub Actions](https://github.com/daojiancha/FundRadar/actions/workflows/test.yml) 在 Windows 和 Linux 运行启动自检、菜单安装和 `tools/check_agent.py`。Linux 另跑完整离线 pytest、Ruff 与演示，容器任务手动触发。以对应提交的工作流结果为准。

复测方法见[安装指南](AGENT_SETUP.md)。下面保留上一版基线，原生 CI 编号和旧用例数均对应当时的版本。

## v0.1.0 Beta 历史记录

本记录区分发布前的原生 CI、本地回归与过去的联网抽样。官方源码入口仅面向 Windows x64 和 Linux x86_64。

## 原生 CI

[GitHub Actions 验证记录](https://github.com/daojiancha/FundRadar/actions/runs/52468791639)对应提交 `2ac0465`，覆盖本版程序和启动脚本。后续提交的检查可在 [Actions](https://github.com/daojiancha/FundRadar/actions/workflows/test.yml) 查看。

- Windows Server 2025 x64 在中文和空格路径中解压源码，调用 `Start-FundRadar.cmd --check`。首次安装及 uv 离线复启都成功读取本机界面、默认设置和虚构日报。故意损坏的启动依赖文件在解压前被拒绝。此检查不涉及实际用户的 Windows 10/11 桌面、浏览器关联和安全软件。
- Ubuntu 26.04 x86_64 使用 Python 3.12 执行锁文件与样例校验、Ruff、243 项 pytest 用例、离线演示和 Linux 脚本自检，均通过。
- 首次 Windows CI 暴露出在部分 PowerShell 环境下无法加载 Get-FileHash 的问题。启动器改用 .NET 计算同一份 SHA-256 摘要，继续与固定值核对。

## 本地验证

| 项目 | 结果与边界 |
|---|---|
| 开发环境 | Python 3.12.14、uv 0.13.9，锁文件一致。含可选 OCR 依赖的开发环境通过 243 项 pytest 用例。禁用外部网络套接字，允许 Unix 本机套接字 |
| 代码与构建 | Ruff 检查和格式检查覆盖应用、测试及工具，JavaScript 语法检查通过。wheel 中包含虚构样例、页面资源、许可证与第三方声明 |
| 离线样例 | 独立脚本对照输入与预期结果。7 条输入剔除 2 条窗外、1 条重复、1 条无关，输出依次为 a2、b1、a1 |
| Chromium | 在临时私有目录验证首次引导、虚构预览、基金代码 000022 筛选、完整导出、分页与日期、定时开关、无效机器人地址拒绝。抽查 320、390、720、740、960、1360 像素页面宽度 |
| Docker | 本地从本版源码构建默认镜像，禁网运行，核对 UID 10001、可写目录、PDFium、示例配置和 3 条公告。未发布镜像 |
| Windows | 校验了脚本指定的 uv 安装包 SHA-256 和解压入口。按锁定哈希离线安装 83 个 Windows 目标依赖，检查 76 个原生扩展的 AMD64 标识。这些静态检查在 Linux 完成，原生启动结果见上方 CI |

## 从源码复测

在完整解压的项目根目录操作。启动脚本会自动准备应用环境，首次安装一般需要联网。自检使用独立临时数据，运行中仅访问本机回环地址。

| 系统 | 命令 |
|---|---|
| Windows x64 命令提示符 | `Start-FundRadar.cmd --check` |
| Linux x86_64 | `sh Start-FundRadar.sh --check` |

自检读取界面、引导状态、空历史、定时初始状态、模拟消息和虚构日报。成功时终端显示 `OK` 和 PDFium 版本。完整测试见[贡献指南](../CONTRIBUTING.md)。CI 为 Windows 设置了含空格、中文路径的首次启动和依赖缓存复测。Docker 检查仅在手动触发工作流时运行。

## 真实来源抽样与限制

以下为之前各模块联网试验的记录，未在本次发布准备中重新采集，不能用作可用率承诺。真实报告、PDF 与网站响应不随源码分发。

- 2026-12-29 北京时间 12:54，使用临时计划、本地规则、近 168 小时窗口与发行人核对。中信银行命中 2 条，正文来自发行人官网。美的集团命中 1 条，正文来自深交所。中国银行查询成功且窗口内无记录。
- 博时 050001 样本曾读取到 2026-09-30 前十大股票。部分沪股附件未能获取。易方达、华夏及其他来源的适用条件见[来源说明](DATA_SOURCES.md)。
- 扫描件曾使用含文字 PDF 渲染出的纯图片副本验证，不能推断真实扫描件准确率。证券代码、金额、日期等必须复核。
- 飞书投递与云模型使用模拟响应测试，未向真实群发送验证消息。无公网服务、多用户鉴权、完整基金库或全市场 PDF 覆盖承诺。
