# 国内 Agent 安装与上架指南

适用 [FundRadar v0.6.0 Beta](https://github.com/daojiancha/FundRadar/releases/tag/v0.6.0-beta) · Windows x64 / Linux x86_64 · 维护者 [daojiancha](https://github.com/daojiancha)

**自己用，首选 WorkBuddy 安装菜单。** 选择演示模式会同时安装技能说明和本机查询服务。**给别人用，先分享 [GitHub 项目](https://github.com/daojiancha/FundRadar)**。如果只上传 Skill，用户还需要配置 MCP。仅支持远程 URL 的平台不能直接运行本版。

### 1. 本地安装

[下载源码](https://github.com/daojiancha/FundRadar/archive/refs/tags/v0.6.0-beta.zip)，解压到长期保留的目录，例如 `C:\FundRadar` 或 `~/FundRadar`。首次安装需联网。Linux 先安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)。已有安装请先读[升级说明](AGENT_SETUP.md)。

**腾讯 WorkBuddy**　退出客户端，Windows 双击 `Install-Agent.cmd`，Linux 运行 `sh Install-Agent.sh`。选 WorkBuddy，回车使用虚构样本。重启后在插件页核对 [MCP 连接](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/MCP-Guide)。菜单已经安装 Skill，无需再上传。只想导入技能时，进入[技能 → 添加技能 → 上传技能](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)，选择技能包，再单独配置 MCP。

**其他本机客户端**　先按第 2 节生成配置。支持 stdio 表示客户端可启动本机命令。下表基于各家官方文档，未逐一登录做原生对话实测。客户端自身支持的系统、版本和组织权限也会影响可用性。

| 客户端 | 安装技能说明 | 添加本机 MCP 服务 |
|---|---|---|
| 字节 TRAE 中国版 IDE | [技能](https://docs.trae.cn/ide_skills) → 创建技能 → 导入本地技能，或将整个 `fundradar` 目录放到项目的 `.trae/skills/` | [设置 → MCP](https://docs.trae.cn/ide_add-mcp-servers) → 添加 → 手动添加，粘贴 JSON。命令路径避免空格，并在目标智能体启用服务 |
| 字节 TraeWork 桌面版 | [插件市场 → 技能 → 上传技能](https://docs.trae.cn/work_skills)，要求 ZIP 根目录有 SKILL.md | [头像 → 设置 → MCP](https://docs.trae.cn/work_remote-mcp-server) → 本地 → 创建 → 手动配置 |
| 腾讯 CodeBuddy IDE | 把 `skills/fundradar` 复制到工作区的 [`.codebuddy/skills/`](https://www.codebuddy.cn/docs/ide/Features/Skills) | [我的 MCP → 配置 MCP](https://www.codebuddy.cn/docs/ide/User-guide/MCP)，合并到 `~/.codebuddy/mcp.json` |
| 阿里 Qoder 桌面版 | [Extensions → Skills → Add Skills → Upload Skill](https://docs.qoder.com/qoder/extension-publishing)，选择 ZIP | [Extensions → Connectors → Add Connector](https://docs.qoder.com/qoder/connectors) → Add custom MCP → JSON，连接本机服务 |
| 阿里 Qwen Code | 整个目录放到 [`~/.qwen/skills/`](https://qwenlm.github.io/qwen-code-docs/zh/users/features/skills/) | 合并到 [`~/.qwen/settings.json`](https://qwenlm.github.io/qwen-code-docs/zh/users/features/mcp/)，重启后运行 `/mcp` |
| 月之暗面 Kimi Code CLI | 整个目录放到 [`~/.kimi/skills/`](https://moonshotai.github.io/kimi-cli/zh/customization/skills.html) | 合并到 [`~/.kimi/mcp.json`](https://moonshotai.github.io/kimi-cli/zh/customization/mcp.html)，用 `kimi mcp list` 检查 |

这里的 `~` 是当前用户主目录。安装完成后应有 `skills/fundradar/SKILL.md` 和同级 `LICENSE`。若客户端导入时只提取指令，请保留许可副本。Kimi Code CLI、Qwen Code 的结论仅适用于对应开发工具，不能推及聊天 App。豆包、元宝、千问等普通聊天入口暂未核实可直接接入本项目的本机服务。

[TRAE 轻量版（扣子相关文档）](https://docs-lite.trae.cn/mcp.md)注明支持 Streamable HTTP 和 SSE，暂不支持 stdio。[Dify 工具](https://docs.dify.ai/zh/cloud/use-dify/workspace/tools#mcp)仅支持 HTTP MCP。FundRadar 网页地址是本机操作界面，不能填作 MCP URL，请勿直接暴露到公网。

### 2. 生成当前电脑的 MCP 配置

在解压后的项目根目录打开终端，选择对应系统。第一行安装运行环境并自检，第二行只打印 JSON，不写客户端设置。保留整个目录，移动后需要重新生成路径。

**Windows PowerShell**

```powershell
.\Start-FundRadar.cmd --check
.\.fundradar\runtime\Scripts\python.exe -I -c "import sys,json;print(json.dumps(dict(mcpServers=dict(fundradar=dict(command=sys.executable,args=['-I','-m','fundradar.agent']))),indent=2))"
```

**Linux**

```sh
sh Start-FundRadar.sh --check
.fundradar/runtime/bin/python -I -c "import sys,json;print(json.dumps(dict(mcpServers=dict(fundradar=dict(command=sys.executable,args=['-I','-m','fundradar.agent']))),indent=2))"
```

备份原配置。空配置可用整段 JSON，已有 `mcpServers` 时只合并里面的 `fundradar` 项，保留其他服务。表单模式选择 stdio，填写生成的 command 和三个独立的 args。卸载时仅移除自己添加的条目与对应技能目录。

**验收**　重启客户端，允许本机服务。先问「用 FundRadar 调 get_source_status，报告数据模式」，确认是 demo。再问「基金 000022 的持仓公司发了什么公告？请给我报告期和证据缺口」。应命中 **1 条虚构的乙公司问询函**，报告期末 2026-06-30，权重 6%，只有标题。只看到技能说明时，先检查 MCP 进程和工具权限。出现真实查询结果时先核对模式。

如需按需查询公开来源，确认数据流后在 args 末尾追加 `"--on-demand"` 并重启。联网可能向数据源发送代码，宿主可能把问题和结果发给云模型。历史披露可能滞后，请勿输入真实持仓金额、账号或密钥。查看[数据边界](DATA_SOURCES.md)和[实测记录](VALIDATION.md)。

### 3. 准备上传文件

只选 `skills/fundradar/` 内的 **SKILL.md 和 LICENSE 两个文件**一起压缩，打开 ZIP 第一层就能看到它们。不要上传整个源码包、本机配置或日报。用于目录复制时保留外层 `fundradar/`。以下命令可在完成自检后制作根目录版 ZIP。

```powershell
Compress-Archive -Path .\skills\fundradar\SKILL.md,.\skills\fundradar\LICENSE -DestinationPath .\FundRadar-skill-root.zip
```

```sh
(cd skills/fundradar && ../../.fundradar/runtime/bin/python -I -m zipfile -c ../../FundRadar-skill-root.zip SKILL.md LICENSE)
```

### 4. 公开上架前检查

本版使用 [MITNC-1.0](LICENSING.md)，许可标识为 `LicenseRef-MITNC-1.0`。仅在平台明确允许该许可、保留第 2 条及完整声明，且类目规则允许时提交。无法选择自定义许可或被要求授予冲突权利时先暂停。以下是可核对的入口，尚未向任何市场提交。

| 渠道 | 如何操作 | 当前限制 |
|---|---|---|
| [腾讯 SkillHub](https://skillhub.cn/tutorials) | 注册 → 个人中心实名认证 → 发布 Skill，按页面选择技能包。也可按教程创建 Token、登录官方 CLI 后执行下方命令 | WorkBuddy 市场有 SkillHub 分类。预检只验证本地打包，不能确认名称、许可、审核或客户端收录。先核对[创作者协议](https://rule.tencent.com/rule/202607210002) |
| [Qoder 开放平台](https://open.qoder.com/) | 完善发布者资料 → My Extensions → Start Publishing → Skill → 上传根目录 ZIP（≤20 MB）→ 填写说明、图标、[自测报告](https://docs.qoder.com/developers/publishing/skills) → 预览送审 | 本包依赖外部本机服务，必须写明前置安装与测试步骤。希望一次交付 MCP 和技能时需另做 [Plugin](https://docs.qoder.com/developers/plugins/package-mcp) |
| [魔搭 MCP 广场](https://modelscope.cn/mcp/servers/create) | 先确认源码可见许可满足收录要求。若允许，按[创建说明](https://www.modelscope.cn/docs/mcp/create)选择自定义创建、仅本地可用，填写仓库、介绍和安装说明 | 提交的是 MCP 服务说明。不要上传 Skill ZIP 或提交带个人绝对路径的配置。本版未提供可托管的 PyPI/npm 包 |
| [ClawHub](https://github.com/openclaw/clawhub/blob/main/docs/skill-format.md#license) | **跳过本版上架**。OpenClaw 用户仍可从项目安装菜单进行本地安装 | 官方要求技能按 MIT-0 发布，不接受单独覆盖许可，和本版 MITNC-1.0 冲突 |

**SkillHub CLI**　从源码根目录执行。账号凭据仅在本人终端按官方教程设置，别放进包里。最后一行会实际提交，只在核对授权与审核要求后单独运行。

```sh
skillhub auth whoami
skillhub publish ./skills/fundradar --dry-run
```

正式提交命令为 `skillhub publish ./skills/fundradar --changelog "v0.6.0 Beta，关联基金历史持仓与沪深公告，需本机 FundRadar MCP"`。

**可粘贴的简介**　FundRadar 持仓雷达由 daojiancha 维护，关联沪深公告与基金已披露持仓，显示报告期、命中原因和证据缺口。需另装 Windows x64 或 Linux x86_64 本机 FundRadar MCP。默认虚构演示，按需联网查询公开来源。无交易、荐股或收益预测功能。源码按 MITNC-1.0 提供。
