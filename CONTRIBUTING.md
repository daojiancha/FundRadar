# 参与开发 · Contributing

欢迎从文档、虚构测试样本、来源适配和桌面兼容性入手。请先用最小虚构样本复现。涉及真实披露时只描述公开来源和时间窗口，不要上传自选、基金持仓、PDF、网页抓包、密钥或真实报告。安全问题请遵循 [安全说明](SECURITY.md)。

Use a small fictional fixture and describe the failure and expected output. Keep personal portfolios, secrets, request captures, reports and original filings out of issues and commits. Check [source terms](docs/DATA_SOURCES.md) before adding a provider.

## 本地检查 · Local checks

Python 3.12 与 uv，首次同步需要联网。The first sync needs network access.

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

单行安装器在构建前校验版本内的运行文件，摘要覆盖 fundradar、examples/demo、技能、许可证、pyproject.toml 和 uv.lock。修改这些内容时请先检查并暂存预期文件。运行 `python -I tools/check_install.py "$(git write-tree)" --print-digest` 获取暂存内容的组合 SHA-256，核对改动后更新 tools/install.py 的 DIGEST。提交后执行 `python -I tools/check_install.py`。请勿复用已发布的标签。
