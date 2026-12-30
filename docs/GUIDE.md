# FundRadar v0.6.0 Beta 使用指南

由 [daojiancha](https://github.com/daojiancha) 维护。安装和再分发前请阅读 [MITNC-1.0 许可说明](LICENSING.md)。

查看[组合保存、通用基金、两季对比和免网页监控](MONITOR.md)。

需要在对话中按中文名查公告或比较多只基金时，请使用 [Agent 安装与查询指南](AGENT_SETUP.md)。网页自选仍按代码配置。

想在 Agent 内使用？请见 [MCP 和 Skill 安装指南](AGENT_SETUP.md)。

## 从解压到第一份日报

1. 把整个源码包解压到自己有写权限的目录，保留隐藏文件。首次安装需要访问 GitHub 和 PyPI。Windows 请选择较短的路径，避免路径过长。请勿在压缩包内运行。
2. Windows 10/11 x64 双击 `Start-FundRadar.cmd`。Linux x86_64 先安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，在项目目录运行 `sh Start-FundRadar.sh`。首次运行会安装 Python 3.12 和锁定依赖。脚本使用 `.fundradar/runtime`，不干扰开发用的 `.venv`。
3. 若浏览器未自动打开，请复制窗口里显示的本机地址。脚本每次会自动选择端口。点「试读日报」，搜索 `000022`，能看到一条虚构的问询公告、两行历史持仓和核对提示。预览不会写入历史。
4. 清空搜索后对照甲公司的预告及更正。导出始终包含整期 3 条。回到「雷达配置」，移除不需要的示例，选择股票或基金类型，按需添加真实代码。只想试一只股票时，可选 `000333`，回看 7 天，启用「提取 PDF 正文」，点「保存并生成」。真实结果取决于发布时间和来源状态。
5. 查看日报的来源提示。在「我的日报」按日期回看旧版本。退出时使用页脚「退出服务」。只关标签页会保留运行中的定时服务。

![雷达配置](studio.png)

### 启动故障自检

在解压后的项目根目录打开终端。Windows 命令提示符运行 `Start-FundRadar.cmd --check`，Linux 执行 `sh Start-FundRadar.sh --check`。首次自检仍会安装依赖。自检使用临时数据目录，不会采集真实公告、调用云模型或发送群消息。

| 现象 | 处理 |
|---|---|
| 无法下载依赖 | 检查 GitHub、PyPI、Python 下载源的网络与证书，勿绕过系统安全保护 |
| 自检正常但没有浏览器 | 在同一台电脑复制启动窗口中的完整地址，无桌面环境改用下方 CLI |
| 日期内没有报告 | 试读不保存。正式采集后先清空日期筛选，再核对启动目录 |
| PDF 只有标题 | 查看附件告警，按原文链接复核。可补充自己有权使用的本地文件 |
| 环境迁移 | 保留私有 `.fundradar/studio` 备份，不跨机器复制 runtime。迁移前关闭定时，核对配置和投递账本后再启用 |

## 手动启动和配置

以下 uv 命令用于开发或无桌面环境。脚本用户不需要重复安装。所有命令均在项目根目录执行。

Linux 和开发环境可安装 [uv](https://docs.astral.sh/uv/)，在项目根目录执行以下命令。首次同步需联网。日常使用只需第二条。

```sh
uv sync --frozen
uv run --offline --frozen fundradar ui --open
```

浏览器打开 [http://127.0.0.1:8877](http://127.0.0.1:8877)。端口冲突可加 `--port 8878`。按 Ctrl+C 停止。页面不依赖 Node、CDN 或浏览器插件。请在可信的单用户电脑使用，不要转发端口。手机布局可以在本机窄窗口查看。

1. 点击「预览示例」离线查看虚构日报。页面初始自选是公开测试代码，按需移除、添加。支持 6 开头的沪股、00 或 30 开头的深股，以及易方达、华夏和博时基金。相同数字的基金和股票要先选对类型。股票简称只内置少量示例，其余显示代码，添加时不查网络。
2. 默认选「本地规则」即可使用。选 DeepSeek 或通义千问后，页面预填模型名，填入对应平台的 API Key，确认数据外发范围，再点「测试连接」。测试会发送一条虚构文本并验证返回的句子编号和主题，可能计费。Ollama 使用本机默认端口。
3. 选回看范围。需要解读时请启用「提取 PDF 正文」或在真实日报中按条补充授权文件。没有正文时只显示标题，不调用模型。
4. 「保存配置」仅写入本机。「保存并生成」向对应数据源查询股票与基金代码，完成后进入「我的日报」。点击标题核对原文，可下载 Markdown 或 JSON。单次采集可能需要几分钟。手动生成不会发送飞书消息。

源码版默认输出根目录为 `.fundradar/studio`，包含 config.json、observations、documents、runs。「我的日报」默认打开最近写入的有效报告。左侧按北京时间选择报告日期，按报告截止时间倒序翻页。点选历史版本只读查看。要补充 PDF 或 TXT 请回到最新一期。按标题、证券代码、基金代码或 PDF 正文筛选只改变显示，下载始终包含整期。用 `--out` 指向独立的私有目录，避免覆盖其他程序的 config.json。不要把目录放入公共同步盘。

## 定时生成和飞书预览

1. 先「保存配置」，再进入「定时与通知」核对已保存的标的和回看时长。启用定时，选北京时间与每天或周一至周五，点「保存定时设置」。工作日选项不排除法定假日。保存时若已过当天时刻，从下个符合条件的日期开始。修改自选、持仓来源、回看或 PDF 等采集设置后请重新确认。定时始终使用本地规则。
2. 让本机服务保持运行，电脑唤醒且联网。可以关闭标签页。点击「退出服务」会停止运行。没有安装开机服务。重新启动时仅补当天错过的任务。每个输出目录每天最多自动尝试一次，中断或失败后请手动生成。周末也要覆盖时，可选择每天或扩大回看范围。
3. 点「预览示例消息」查看虚构内容。若要推送，请启用飞书、提供官方自定义机器人地址、确认群成员有权查看，再保存。地址只存本次服务内存。也可以在启动服务前通过密钥管理器设置 `FUNDRADAR_FEISHU_URL`。重启后缺少匹配地址只生成本地日报，更换接收目标需重新授权。首次发送可能包含回看期内所有尚未通知的条目。详见下方去重与回执说明。
4. 「刷新状态」可查看下次计划与上次执行结果，会放弃未保存的定时编辑。取消定时并保存会同时关闭群通知。多个实例请使用不同输出目录，避免各自的内存地址不同。

![本机定时设置，默认关闭](schedule.png)

## 安装和离线演示

推荐 Python 3.12 和 uv。首次安装需要联网下载依赖，包括 [Horizon 的锁定提交](https://github.com/Thysrael/Horizon/tree/d90bdd6f7ab5be3619d661e1e4c64fc903191637)。请在项目根目录执行。

```sh
uv sync --frozen
uv run --offline --frozen fundradar demo --out .fundradar/demo
uv run --offline --frozen pytest -q
```

演示固定在北京时间 2026-10-20 08:00，回看 24 小时。7 条输入排除 2 条窗外、1 条重复和 1 条无关公告，得到 3 条。每次运行将 report.md 和 report.json 成对保存到输出目录下独立的 runs 子目录中。命令行会打印文件路径。

## 回放自己的样例

复制 examples/demo 到不纳入版本管理的 private/，修改 config.json、notices.jsonl 和 holdings.csv。路径相对配置文件，股票代码保留市场前缀和前导零。只关注股票时可省略 holdings。demo 只支持本地 JSONL，不能在输入行指定 source。公告原文 body 可省略。字段示例见 [holdings.csv](../examples/demo/holdings.csv) 和 [notices.jsonl](../examples/demo/notices.jsonl)。

```sh
uv run --offline --frozen fundradar demo --config private/config.json --as-of 2026-10-20T08:00:00+08:00 --hours 24 --out .fundradar/private
```

退出码 0 表示正常，1 表示本地输入或输出失败，2 表示部分基金缺少可用披露或 CLI 参数错误。数据不足不会被当成已确认的零持仓。默认输出含证券和基金标识，仅留在本地。

## 采集真实公告

仅查询已配置且命中自选或历史持仓的证券。请先阅读 [来源说明与实测记录](DATA_SOURCES.md)。示例是公开测试证券。默认回看 24 小时，按当前时点运行，--hours 可设 1 至 168。uv 的 --offline 只禁止包管理联网，run 会访问配置的来源。

```sh
uv run --offline --frozen fundradar run --config examples/live/issuer-match.json --out .fundradar/banks
uv run --offline --frozen fundradar run --config examples/live/bosera.json --out .fundradar/bosera
uv run --offline --frozen fundradar run --config examples/live/shenzhen.json --out .fundradar/sz
uv run --offline --frozen fundradar run --config examples/live/markets.json --out .fundradar/markets
uv run --offline --frozen fundradar run --config examples/live/issuer.json --out .fundradar/issuer
uv run --offline --frozen fundradar run --config examples/live/shanghai.json --out .fundradar/live
uv run --offline --frozen fundradar run --config examples/live/shanghai.json --as-of 2026-10-31T08:00:00+08:00 --out .fundradar/history
uv run --offline --frozen fundradar run --config examples/live/beone.json --hours 168 --out .fundradar/sec
```

issuer-match 以交易所为公告来源。启用 `issuer_pdf` 和 `fetch_pdf` 后，对中国银行 601988、中信银行 601998 已过入库当日的记录，按股票、入库日和完整标题在对应官网寻找唯一匹配，再核对 PDF 首页的证券代码与标题。界面标题打开正文，另保留交易所入口。两处文件未做逐字等同鉴定。其他沪股仍只尝试上交所附件，可能遇到验证或超时。

bosera 从博时产品页读取默认季度并查询前十股票，核对市值、占净值比和行业合计。shenzhen 只查美的集团。markets 合并沪深自选股、华夏 000001 和易方达 110022。issuer 是单独的中国银行官网示例，仅限获准的个人非商业核对，不会自动为其他沪股获取附件。这些示例均启用附件尝试。上交所、深交所和发行人的日期含义有别，详见[来源说明](DATA_SOURCES.md)。美国 SEC 订阅只表示同一发行人，使用 Horizon RSS 适配器。巨潮在线路径未启用，可导入授权文件。

每次运行在独立目录写报告。来源全部失败时仅写 diagnostics.json 并返回 3；部分失败、缺披露或订阅缺口返回 2。正常无匹配返回 0。CLI 参数错误也会返回 2，本地配置与输出错误为 1。网络源与本地文件可并用。真实结果不提交到 Git。

## 基金持仓自动更新

```sh
uv run fundradar run --config examples/live/portfolio.json --hours 168 --out .fundradar/portfolio
```

此示例查询招商银行和易方达 110022 的已披露持仓，开启 PDF 尝试。仅用于个人获准的低频核对。易方达用 `sync_efunds`，华夏用 `sync_chinaamc`，博时用 `sync_bosera`。代码必须已在 watch.funds 内，同一代码只能配置一家管理人，每次实时生成都会检查（三家合计最多 5 只），仅接收完整、可核对的沪深前十大股票。变化时以新快照保存到本次输出目录的 observations。页面没有精确披露时刻，首次观测时点写入 disclosed_at，observed=true。指定 --as-of 时只读历史持仓快照，公告源仍会联网。不会把后来采集的持仓提前使用。同步异常时保留可用快照并告警。其他基金继续使用授权 CSV。

来源 `{"kind":"sse_watch"}` 和 `{"kind":"szse_watch"}` 分别对自选和持仓中的沪股、深股自动配源，每个市场最多自动查询 20 只，自选优先。未配源和超出数量的股票提示未覆盖。lookback_hours 默认 24，命令行 --hours 优先。不要根据历史持仓推断实时净值或仓位。

## 选择模型

| 解读方式 | 默认模型 | 服务与密钥 |
|---|---|---|
| 本地规则 | 无 | 默认方式 |
| DeepSeek | deepseek-flash | [官方 API](https://api-docs.deepseek.com/zh-cn/)，DEEPSEEK_API_KEY |
| 通义千问 | qwen-plus | [百炼 Chat 兼容接口](https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope)，北京公共域名，DASHSCOPE_API_KEY |
| Ollama | qwen2.5:0.5b | 本机 127.0.0.1:11434，按需设置 FUNDRADAR_OLLAMA_KEY |

页面填写的云端密钥只用于当前页面发起的测试或生成，切换模型或刷新页面后重填。可由密钥管理器在启动前设置对应环境变量，页面只提示是否存在。保存配置会记住授权选择，切回「本地规则」并保存即可关闭。模型名可按服务商当前可用清单修改。外部调用遵守平台条款、内容授权与费用规则。

命令行使用时将以下 ai 对象放入私有配置，密钥仅从环境变量读取。通义千问将 provider 换成 qwen、model 换成 qwen-plus。未明确授权不能启用远端。仅向固定官方 HTTPS 地址发送模型参数、固定提示、主题和正文候选句，不单独传自选列表、关联基金、持仓比例、配置文件或原文链接。候选句本身可能含敏感信息。只提交允许第三方处理的材料。请求失败时只回退本地规则，不切换其他供应商。

```json
{"ai":{"enabled":true,"provider":"deepseek","model":"deepseek-flash","allow_remote":true}}
```

### 选句规则与本机推理

默认只用本地规则提取完整句子。启用后，模型只能选择一至两个候选句编号并回传核对主题。报告由程序回查原句，标注“AI 辅助选句”、候选句号及原文入口。逻辑见 [evidence.py](../fundradar/evidence.py)。仅有标题时不给出模型解读。核对建议为固定模板。

机器上已有 Ollama 时，先在本机准备模型并启动服务，再执行：

```sh
ollama pull qwen2.5:0.5b
uv run --offline --frozen fundradar run --config examples/local/ai.json --as-of 2026-10-20T08:00:00+08:00 --out .fundradar/ai
```

支持本机 OpenAI 兼容的 /v1/chat/completions。参见 [配置示例](../examples/local/ai.json)。只允许 127.0.0.1 和 [::1]，不跟随重定向，不继承网络代理或 OpenAI 环境变量中的请求头。本地服务如需鉴权，请单独设置 FUNDRADAR_OLLAMA_KEY。请确认服务本身不会把数据转发到云端。最多选 5 条有合适句子的公告，每条前 20 个长度不超过 160 字符的候选句，单条 15 秒。超时、返回多余字段、编号或主题不合法时回退规则，并在报告中列出警告。文中含可疑指令或交易建议时可能只显示标题。

### PDF 与授权文本

PDFium 随依赖安装，单独进程解析。浏览器和 Markdown 中的页码可用于回查，部分阅读器会忽略链接里的 `#page=`，此时请手动翻页。

- `fetch_pdf` 默认关闭。开启后只从已核对的交易所或发行人地址下载。每次最多尝试 5 份，每份不超过 8 MB，读取前 5 页文字。遇请求失败或非 PDF，暂停该站本轮下载，继续其他来源。附件缺失会在日报中说明，不单独改变退出码。扫描件可选本机 OCR。
- 网络 PDF 的 report.json 记录 SHA-256、已读页数和摘录所在页。正文开头有明确证券代码时核对目标代码。数字只从摘录中选取，最多 8 项，可能是投票股数、交易上限等，务必结合上下文核对。表格、换行和附注可能影响提取。
- 使用同一输出目录时，从最多 60 份更早的本机日报中查找同一来源、股票和标题的较早 PDF 摘录，匹配时忽略空白和四位公历年份。仅供对读，不自动计算增减。
- 可使用 JSONL 的 body、RSS 摘要或 CLI 中的 `"documents":{"https://example.org/a1":"notice.pdf"}`，精确匹配主原文 URL，路径相对配置文件。也接受不超过 2 MB 的 UTF-8 .txt。缺文件或版本冲突时保留原有来源。
- 在界面上补充 PDF 或 TXT 时，请先确认文件与该公告对应。只将提取的文本写入本机 documents 目录，按 URL 摘要命名。下次在此界面生成且同一链接仍在窗口内时优先使用。不会修改历史日报。删除该文本可取消映射。请妥善保管正文和持仓文件。

### 扫描件 OCR

退出服务后，Windows 在命令提示符中运行 `Start-FundRadar.cmd --ocr`，Linux 执行 `sh Start-FundRadar.sh --ocr`，安装成功后启动器会保留 OCR 支持。用 uv 手动运行时，执行以下命令。首次安装需访问 PyPI 和 GitHub。后续运行保留 `--extra ocr`。

```sh
uv sync --frozen --extra ocr
uv run --frozen --extra ocr python tools/setup_ocr.py
uv run --offline --frozen --extra ocr fundradar ui --open
```

开启「本机识别扫描件」或在私有配置设置 `"ocr": true`。网络下载还需打开 PDF 选项。手动上传前先保存设置。程序只在前 5 页全部没有文字时识别前 2 页，混合文档、残留文字层、手写字和表格可能漏识别。识别内容不送入模型，不做数字汇总和历史对照。保留的识别文字会在报告中标记 OCR，原句也可能有错，尤其注意小数点、金额和人名。上传后在 documents 目录保存的 .ocrtext 属于本机明文，下次使用同一公告地址时可复用。

## 命令行飞书通知与回执处理

下方前两步用于命令行。页面版通过「定时与通知」授权。两种方式共用投递逻辑，处理页面未决回执时，请把配置路径换成实际输出目录下的 config.json，并使用该输出目录。

1. 在私有配置中设置 `"feishu":{"enabled":true}`，机器人地址通过受信任的密钥管理器注入环境变量 FUNDRADAR_FEISHU_URL。只支持无需额外签名的 open.feishu.cn 自定义机器人。不要把地址写入命令、仓库或日志。
2. 先不带 --notify 运行并检查本地报告。确认群成员有权查看公告后，显式加 --notify 才会发出消息。它会披露新公告数量、前 3 个标题、适合转发的 HTTPS 链接及覆盖缺口提示，可能间接透露关注的资产。不会附上持仓表、基金权重或模型摘录。
3. 本地报告落盘后才预留批次。成功一次登记整个批次，只有前 3 条在飞书展示，其余在本地。历史公告重跑不会自动重发。新版本可能生成新事件。换配置绝对路径、换输出根目录、清空账本会破坏去重连续性。

```sh
uv run fundradar run --config private/config.json --out .fundradar/live --notify
```

返回码 2 也可能代表通知失败或送达结果未确定。查看运行目录的 delivery.json。明确拒绝会在下次相同事件再次入窗时重试。超时、崩溃产生的 unknown 或 pending 批次不会自动重发。先查群消息，再把下方 RUN_ID 替换为 unresolved 中的原批次目录名，已送达用 sent，确认未送达用 failed。此命令只更新本机 SQLite，不能撤回消息。收据是运行时快照，飞书请求不跟随重定向。远端回执缺失时无法保证严格一次。

```sh
uv run fundradar delivery resolve --config private/config.json --out .fundradar/live --run-id RUN_ID --status sent
```

## Docker 和定时运行

在仓库根执行。构建需联网，使用 Docker BuildKit。企业代理环境可向构建命令加 `--secret id=build_ca,src=/etc/ssl/certs/ca-certificates.crt` 挂载已信任的 CA 包，勿禁用 TLS 校验。

```sh
docker build -t fundradar:dev .
docker run --rm --network none fundradar:dev demo --out /tmp/demo
docker run --rm -v fundradar-data:/app/.fundradar fundradar:dev run --config examples/live/shanghai.json --out .fundradar
```

第一条运行命令是断网自检，临时容器退出即清理。第二条保留命名卷。容器以 UID 10001 运行，挂载私有目录时请给该用户配置和输入文件只读权限、输出目录写权限。容器回环地址指向容器本身，主机 Ollama 请使用本机 CLI。镜像不包含模型权重。

可选的主机 cron 示例（上海时区，按实际路径替换）。默认不推送，本项目不安装任何定时任务。

```cron
0 8 * * * cd /opt/fundradar && /opt/fundradar/.venv/bin/fundradar run --config /opt/fundradar/private/config.json --out /opt/fundradar/.fundradar/live
```

按季度更新持仓 CSV，保留历史快照和带时区的披露时间。日志、历史报告按需要在本机清理，备份并保留 delivery.sqlite3。升级代码后执行 uv sync --frozen 并先重跑 demo。详见 [安全说明](../SECURITY.md)、[验证记录](VALIDATION.md)、[English](../README.en.md) 和 [Horizon 许可](../THIRD_PARTY_NOTICES.md)。
