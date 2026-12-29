import asyncio
import json

import httpx
import pytest

from fundradar.bridge.ai import choose_evidence
from fundradar.models import AIOptions


@pytest.mark.parametrize(
    ("provider", "host", "path", "key_env"),
    [
        ("deepseek", "api.deepseek.com", "/chat/completions", "DEEPSEEK_API_KEY"),
        (
            "qwen",
            "dashscope.aliyuncs.com",
            "/compatible-mode/v1/chat/completions",
            "DASHSCOPE_API_KEY",
        ),
    ],
)
def test_remote(monkeypatch, provider, host, path, key_env):
    calls = []

    async def fake(self, req):
        calls.append(req)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"topic":"profit_basis","sentence_ids":[1]}'
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", fake)
    monkeypatch.setenv(key_env, "token")
    monkeypatch.setenv("OPENAI_CUSTOM_HEADERS", "X-Test: forbidden")
    options = AIOptions(provider=provider, enabled=True, allow_remote=True)
    choice = asyncio.run(choose_evidence(["测试。"], "profit_basis", options=options))
    assert choice.sentence_ids == [1]
    (req,) = calls
    assert str(req.url) == "https://" + host + path
    assert (
        req.headers["authorization"] == "Bearer token" and "x-test" not in req.headers
    )
    assert b"token" not in req.content.replace(b"max_tokens", b"")
    assert json.loads(req.content)["model"].startswith(provider)
    assert "token" not in options.model_dump_json()


@pytest.mark.parametrize(
    "extra",
    [
        {},
        {"allow_remote": True, "base_url": "http://127.0.0.1/v1"},
        {"allow_remote": True, "api_key": "secret"},
        {"allow_remote": "true"},
    ],
)
def test_remote_requires_consent(extra):
    with pytest.raises(ValueError):
        AIOptions(enabled=True, provider="deepseek", **extra)


def test_missing_key_and_redirect(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    calls = []

    async def fake(self, req):
        calls.append(req)
        return httpx.Response(307, headers={"Location": "https://example.org"})

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", fake)
    options = AIOptions(enabled=True, provider="deepseek", allow_remote=True)

    def call():
        return asyncio.run(choose_evidence(["测试。"], "profit_basis", options=options))

    with pytest.raises(ValueError):
        call()
    assert not calls
    options._session_key = "fake-secret"
    assert "fake-secret" not in repr(options) + options.model_dump_json()
    with pytest.raises(httpx.HTTPStatusError):
        call()
    assert len(calls) == 1
