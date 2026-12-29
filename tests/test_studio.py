import asyncio

import pytest

from fundradar.config import load_config
from fundradar.studio import execute, permitted


def call(path, action, **payload):
    return asyncio.run(execute(path, action, payload))


def test_studio_save_and_reload(tmp_path):
    settings = call(tmp_path, "load")["settings"]
    settings.update(
        provider="deepseek",
        model="deepseek-flash",
        consent=True,
        funds=["F.110022"],
        hours=72,
    )
    call(tmp_path, "save", settings=settings, key="do-not-store")
    assert call(tmp_path, "load")["settings"] == settings
    config = load_config(tmp_path / "config.json")
    assert config.ai.provider == "deepseek" and config.ai.allow_remote
    assert config.sync_efunds == ["F.110022"] and not config.feishu.enabled
    assert not any(
        b"do-not-store" in p.read_bytes() for p in tmp_path.iterdir() if p.is_file()
    )
    example = call(tmp_path, "demo")
    assert len(example["report"]["events"]) == 3 and "虚构" in example["markdown"]


@pytest.mark.parametrize(
    "change",
    [
        {"provider": "deepseek", "consent": False},
        {"provider": "qwen", "base_url": "https://example.org"},
        {"stocks": [], "funds": []},
        {"holdings": "/etc/passwd"},
        {"hours": 999},
        {"stocks": ["SZ.600001"]},
    ],
)
def test_bad_settings(tmp_path, change):
    settings = call(tmp_path, "load")["settings"] | change
    with pytest.raises(ValueError):
        call(tmp_path, "save", settings=settings)
    assert not (tmp_path / "config.json").exists()


def test_request_validation():
    headers = {
        "Host": "127.0.0.1:8877",
        "Origin": "http://127.0.0.1:8877",
        "X-FundRadar": "token",
        "Content-Type": "application/json",
    }
    assert permitted(headers, 8877, "token")
    for k in headers:
        assert not permitted(headers | {k: "other"}, 8877, "token")


def test_test_connection(monkeypatch, tmp_path):
    from fundradar.bridge import ai
    from fundradar.models import EvidenceChoice

    async def fake(parts, category, *, options):
        assert len(parts) == 1 and "示例" in parts[0]
        assert options._session_key == "fake" and options.provider == "qwen"
        return EvidenceChoice(sentence_ids=[1], topic=category)

    monkeypatch.setattr(ai, "choose_evidence", fake)
    settings = call(tmp_path, "load")["settings"] | {
        "provider": "qwen",
        "model": "qwen-plus",
        "consent": True,
    }
    assert call(tmp_path, "test", settings=settings, key="fake")["ok"]
    assert not (tmp_path / "config.json").exists()


@pytest.mark.parametrize("provider", ["deepseek", "qwen"])
def test_ui_to_model_and_report(provider, tmp_path, monkeypatch):
    import base64
    import json
    from datetime import timedelta

    import httpx

    from fundradar import pipeline
    from fundradar.models import Batch, Notice

    url = "https://www.sse.com.cn/example.pdf"

    async def collect(config, index, since, until):
        return [
            Batch(
                source="sse:SH.600036",
                coverage=index.targets,
                status="success",
                items=[
                    Notice(
                        source="sse:SH.600036",
                        stock_id="SH.600036",
                        title="测试业绩预告",
                        id="local-test",
                        url=url,
                        published_at=until - timedelta(minutes=2),
                    )
                ],
            )
        ]

    calls = []

    async def fake(self, request):
        calls.append(request)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {"topic": "profit_basis", "sentence_ids": [2]}
                            )
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(pipeline, "collect", collect)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", fake)
    settings = call(tmp_path, "load")["settings"] | {
        "provider": provider,
        "model": "test-model",
        "consent": True,
    }
    key = "temp-private-key"
    first = call(tmp_path, "run", settings=settings, key=key)
    assert not calls and first["report"]["events"][0]["mode"] == "title_only"
    text = base64.b64encode("公司发布公告。预计收入增加。".encode()).decode()
    with pytest.raises(ValueError):
        call(tmp_path, "import", url="https://other.site", data=text)
    call(tmp_path, "import", url=url, data=text)
    report = call(tmp_path, "run", settings=settings, key=key)
    (request,) = calls
    assert request.headers["authorization"] == "Bearer " + key
    assert b"600036" not in request.content and b"sse.com" not in request.content
    assert report["report"]["events"][0]["excerpt"] == "预计收入增加。"
    assert "AI 辅助选句" in report["markdown"]
    assert not any(
        key.encode() in f.read_bytes() for f in tmp_path.rglob("*") if f.is_file()
    )


def test_missing_cloud_key_does_not_run(tmp_path, monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    settings = call(tmp_path, "load")["settings"] | {
        "provider": "deepseek",
        "model": "deepseek-flash",
        "consent": True,
    }
    with pytest.raises(ValueError, match="API Key"):
        call(tmp_path, "run", settings=settings)
    assert not (tmp_path / "config.json").exists()


def test_model_field_cannot_store_key(tmp_path):
    settings = call(tmp_path, "load")["settings"] | {
        "provider": "deepseek",
        "model": "sk-accidental-secret",
        "consent": True,
    }
    with pytest.raises(ValueError):
        call(tmp_path, "save", settings=settings)
    assert not (tmp_path / "config.json").exists()


def test_chinaamc_only_save(tmp_path):
    settings = call(tmp_path, "load")["settings"]
    settings.update(stocks=[], chinaamc=["F.000001"])
    call(tmp_path, "save", settings=settings)
    assert call(tmp_path, "load")["settings"] == settings
    config = load_config(tmp_path / "config.json")
    assert config.watch.funds == config.sync_chinaamc == ["F.000001"]
    assert {s.kind for s in config.sources} == {"sse_watch", "szse_watch"}
