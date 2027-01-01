# 参与开发 · Contributing

欢迎从文档、虚构测试样本、来源适配和桌面兼容性入手。请先用最小虚构样本复现。涉及真实披露时只描述公开来源和时间窗口，不要上传自选、基金持仓、PDF、网页抓包、密钥或真实报告。安全问题请遵循 [安全说明](SECURITY.md)。

Use a small fictional fixture and describe the failure and expected output. Keep personal portfolios, secrets, request captures, reports and original filings out of issues and commits. Check [source terms](docs/DATA_SOURCES.md) before adding a provider.

## 本地检查 · Local checks

Python 3.12 与 uv，独立 Skill 安装验证还需要 Node.js 22.20+。首次同步需要联网。The first sync needs network access.

```sh
uv sync --frozen
python tools/check_demo.py
uv run --offline --frozen ruff check fundradar tests tools
uv run --offline --frozen ruff format --check fundradar tests tools
uv run --offline --frozen pytest -q --disable-socket --allow-unix-socket
uv run --offline --frozen python tools/check_launch.py
```

新增来源请说明时间口径、允许访问方式、限频、失败和空结果的区别。用模拟响应覆盖缺字段、过期、重复、更正和不可用情况。保持网络调用与真实机器人投递关闭。前端改动请测试窄屏和首次启动。仅维护 Windows x64 与 Linux x86_64 两条源码路径。原生启动自检见[使用指南](docs/GUIDE.md)。

Describe timestamps, permitted access, request limits and failure behavior. Use mocked responses for provider changes. Never send live messages in tests. Include narrow-screen and first-run checks for UI changes. State which platforms you actually tested.

## 运行文件变更

单行安装器在构建前校验版本内的运行文件，摘要覆盖 fundradar、examples/demo、技能、许可证、pyproject.toml 和 uv.lock。修改这些内容时请先检查并暂存预期文件。运行 `python -I tools/check_install.py "$(git write-tree)" --print-digest` 获取暂存内容的组合 SHA-256，核对改动后更新 tools/install.py 的 DIGEST。同步更新 skills/fundradar/scripts/setup.mjs 的 digest。用 `sha256sum tools/install.py` 核对 LF 原文并更新 setup.mjs 的 installerHash。按下文重新生成下载包，全部暂存后执行 `python -I tools/check_install.py "$(git write-tree)"`。请勿复用已发布的标签。

## 贡献授权 · Contribution terms

项目维护者为 [daojiancha](https://github.com/daojiancha)。提交代码、文档或测试前，请阅读 [MITNC-1.0 全文](LICENSE)和[许可说明](docs/LICENSING.md)。提交拟纳入本项目的原创贡献，表示你有权以 MITNC-1.0 授权该贡献，包括第 2 条的排除和传递要求。贡献者保留自己的版权。引入第三方材料时请列出来源和原许可证，并说明分发依据。请勿提交未经授权的材料。

By submitting original work for inclusion, you confirm you have the right to license your contribution under MITNC-1.0, including Section 2, and do so. You retain your copyright. Identify third-party material and its license separately. Check [the license guide](docs/LICENSING.md) before sharing a contribution with hosted tools.

独立技能目录的 LICENSE 须与根目录一致。更新许可或版本后请检查安装、卸载和失败回滚，并执行 `python tools/package_skill.py` 生成两个包含 SKILL.md、LICENSE 和 scripts/setup.mjs 的分发包。把 dist 下带 -root- 的文件复制到 downloads/FundRadar-skill.zip，测试会逐字比较。
