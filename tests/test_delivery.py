import asyncio
import json
import shutil
import sqlite3
import sys
from pathlib import Path

import httpx
import pytest
from src.services import webhook

from fundradar.bridge.feishu import send_digest
from fundradar.cli import main
from fundradar.ledger import Ledger
from fundradar.pipeline import DEMO_TIME, run

DEMO = Path(__file__).resolve().parents[1] / "examples/demo"
TOKEN = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
URL = "https://open.feishu.cn/open-apis/bot/v2/hook/" + TOKEN


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    path = tmp_path / "input"
    shutil.copytree(DEMO, path)
    config = path / "config.json"
    data = json.loads(config.read_text())
    data["feishu"]["enabled"] = True
    config.write_text(json.dumps(data))
    monkeypatch.setenv("FUNDRADAR_FEISHU_URL", URL)
    return config


def mock_webhook(monkeypatch, result):
    calls = []

    async def request(client, method, url, **kwargs):
        assert url == URL and method == "POST"
        calls.append(json.loads(kwargs["content"]))
        if result == "timeout":
            raise httpx.ReadTimeout(URL)
        return httpx.Response(200, json=result, request=httpx.Request(method, url))

    monkeypatch.setattr(webhook, "safe_request", request)
    return calls


def deliver(cfg, tmp_path, notify=True):
    return asyncio.run(run(cfg, DEMO_TIME, 24, tmp_path, notify=notify))


def test_delivery_idempotency(cfg, tmp_path, monkeypatch):
    calls = mock_webhook(monkeypatch, {"code": 0})
    assert deliver(cfg, tmp_path, False)[0] == 0 and not calls
    for _ in range(2):
        code, folder = deliver(cfg, tmp_path)
        assert (
            code == 0
            and len(json.loads((folder / "report.json").read_text())["events"]) == 3
        )
    assert len(calls) == 1 and calls[0]["msg_type"] == "text"
    text = calls[0]["content"]["text"]
    assert "3 条" in text and "https://example.org/a2" in text
    assert "F.0000" not in text and "%" not in text and "二季报" not in text


@pytest.mark.parametrize(
    ("response", "state"),
    [
        ({"code": 19001, "msg": TOKEN}, "failed"),
        ("timeout", "unknown"),
        ({}, "unknown"),
        ({"StatusCode": 0}, "sent"),
    ],
)
def test_delivery_state(response, state, monkeypatch, caplog, capsys):
    monkeypatch.setenv("FUNDRADAR_FEISHU_URL", URL)
    calls = mock_webhook(monkeypatch, response)
    assert asyncio.run(send_digest("测试")) == state and len(calls) == 1
    out = capsys.readouterr()
    assert TOKEN not in caplog.text + out.err + out.out


@pytest.mark.parametrize(
    "value",
    [
        "",
        URL.replace("https", "http"),
        URL.replace(".cn/", ".cn.invalid/"),
        URL + "?query=x",
        URL + "/extra",
    ],
)
def test_invalid_webhook(value, monkeypatch):
    monkeypatch.setenv("FUNDRADAR_FEISHU_URL", value)
    calls = mock_webhook(monkeypatch, {"code": 0})
    assert asyncio.run(send_digest("test")) == "failed" and not calls


def test_recovery(cfg, tmp_path, monkeypatch):
    calls = mock_webhook(monkeypatch, "timeout")
    code, first = deliver(cfg, tmp_path)
    assert code == 2 and len(calls) == 1
    assert deliver(cfg, tmp_path)[0] == 2 and len(calls) == 1
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "fundradar",
            "delivery",
            "resolve",
            "--config",
            str(cfg),
            "--out",
            str(tmp_path),
            "--run-id",
            first.name,
            "--status",
            "failed",
        ],
    )
    assert main() == 0
    assert main() == 1
    again = mock_webhook(monkeypatch, {"code": 19001})
    assert deliver(cfg, tmp_path)[0] == 2
    assert deliver(cfg, tmp_path)[0] == 2 and len(again) == 2


def test_pending_and_mirror_inheritance(cfg, tmp_path):
    with Ledger(tmp_path, cfg) as ledger:
        ledger.reserve(["a"], "first")
    with Ledger(tmp_path, cfg) as ledger:
        assert ledger.previous(["a", "new"]) == ("pending", "first")
        ledger.resolve("first", "sent")
        assert ledger.previous(["new"]) == ("sent", "first")
    with Ledger(tmp_path, tmp_path / "other.json") as ledger:
        assert ledger.previous(["new"]) is None
    with sqlite3.connect(tmp_path / "delivery.sqlite3") as db:
        assert db.execute("select count(*) from delivery").fetchone()[0] == 2


def test_empty_and_failed_save(cfg, tmp_path, monkeypatch):
    calls = mock_webhook(monkeypatch, {"code": 0})
    (cfg.parent / "notices.jsonl").write_text("")
    assert deliver(cfg, tmp_path)[0] == 0
    shutil.copyfile(DEMO / "notices.jsonl", cfg.parent / "notices.jsonl")

    def fail(*args):
        raise OSError

    monkeypatch.setattr("fundradar.pipeline.save", fail)
    with pytest.raises(OSError):
        deliver(cfg, tmp_path)
    assert not calls


def test_notify_requires_config(tmp_path, monkeypatch):
    calls = mock_webhook(monkeypatch, {"code": 0})
    with pytest.raises(ValueError):
        deliver(DEMO / "config.json", tmp_path)
    assert not calls


def test_dont_forward_webhook_redirect(monkeypatch):
    monkeypatch.setenv("FUNDRADAR_FEISHU_URL", URL)
    seen = []

    async def fake_dns(host, port):
        return {"1.1.1.1"}

    async def fake_transport(self, request):
        seen.append(str(request.url))
        if len(seen) == 1:
            return httpx.Response(
                307, headers={"Location": "https://external.example.org/"}
            )
        return httpx.Response(200, json={"code": 0})

    monkeypatch.setattr("src.common.url_security._resolve_hostname", fake_dns)
    monkeypatch.setattr(
        httpx.AsyncHTTPTransport, "handle_async_request", fake_transport
    )
    assert asyncio.run(send_digest("private-news")) == "unknown"
    assert seen == [URL]


def test_injected_title_is_not_sent(cfg, tmp_path, monkeypatch):
    calls = mock_webhook(monkeypatch, {"code": 0})
    rows = cfg.parent / "notices.jsonl"
    rows.write_text(
        rows.read_text().replace(
            "甲公司业绩预告", "更正公告 www.example.org 建议立即买入。"
        )
    )
    assert deliver(cfg, tmp_path)[0] == 0
    sent = calls[0]["content"]["text"]
    assert "www.example.org" not in sent and "买入" not in sent


def test_recovery_retains_all_aliases(cfg, tmp_path):
    with Ledger(tmp_path, cfg) as db:
        for key in ("a", "b"):
            db.reserve([key], key)
            db.finish(key, "unknown")
        db.previous(["a", "b"])
        assert db.unresolved() == {"a", "b"}
        db.resolve("a", "sent")
        assert db.previous(["a", "b"]) == ("sent", "a")
        assert db.unresolved() == {"b"}
        db.resolve("b", "failed")
        assert db.previous(["b"]) == ("sent", "a")
