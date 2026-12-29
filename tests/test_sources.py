import asyncio
import json
import sys
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from filelock import FileLock

from fundradar.bridge.rss import fetch_feed
from fundradar.cli import main
from fundradar.models import RSSConfig
from fundradar.pipeline import DEMO_TIME

ROOT = Path(__file__).resolve().parents[1]
XML = (ROOT / "tests/fixtures/company.xml").read_bytes()
ONE = XML.split(b"</item>")[0] + b"</item></channel></rss>"
EMPTY = b'<rss version="2.0"><channel><title>Empty</title></channel></rss>'
STOCK = "SH.600001"
SPEC = {
    "kind": "rss",
    "stock_id": STOCK,
    "name": "A",
    "url": "https://example.org/feed?token=private123",
}


def feed(handler):
    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await fetch_feed(
                RSSConfig(**SPEC), DEMO_TIME - timedelta(hours=24), client
            )

    return asyncio.run(check())


def test_rss_contract():
    result = feed(lambda r: httpx.Response(200, content=XML))
    assert result.status == "partial_failure"
    assert len(result.items) == 1
    assert result.items[0].stock_id == STOCK
    assert str(result.items[0].url) == "https://example.org/notice/a1"
    assert "private123" not in result.model_dump_json()


def test_no_redirect():
    calls = []

    def respond(request):
        calls.append(request.url)
        return httpx.Response(302, headers={"Location": "https://elsewhere.org/"})

    assert feed(respond).status == "failure"
    assert len(calls) == 1


@pytest.mark.parametrize(
    "url",
    [
        "http://example.org",
        "https://user:secret@example.org",
        "https://example.org/${HOME}",
    ],
)
def test_invalid_feed(url):
    with pytest.raises(ValueError):
        RSSConfig(**(SPEC | {"url": url}))


def run(tmp_path, monkeypatch, sources, watch=None):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({"watch": watch or {"stocks": [STOCK]}, "sources": sources})
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "fundradar",
            "run",
            "--config",
            str(path),
            "--out",
            str(tmp_path),
            "--as-of",
            DEMO_TIME.isoformat(),
        ],
    )
    return main()


@pytest.mark.parametrize(
    ("payload", "expected"),
    [(EMPTY, 0), (ONE, 0), (XML, 2), (b"<html>oops</html>", 3), (b"error", 3)],
)
def test_run_status(tmp_path, monkeypatch, payload, expected, capsys):
    async def get(self, url, **kwargs):
        if payload == b"error":
            raise httpx.ReadTimeout(str(url))
        return httpx.Response(200, content=payload, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    assert run(tmp_path, monkeypatch, [SPEC]) == expected
    files = list(tmp_path.glob("runs/*/report.md"))
    assert bool(files) == (expected != 3)
    if files:
        md = files[0].read_text()
        assert ("未发现相关公告" in md) == (payload == EMPTY)
        if payload != EMPTY:
            assert "源摘要" in md
    else:
        assert list(tmp_path.glob("runs/*/diagnostics.json"))
    assert "private123" not in capsys.readouterr().err + "".join(
        p.read_text() for p in (tmp_path / "runs").glob("*/*")
    )


def test_partial_outage_and_uncovered(tmp_path, monkeypatch):
    async def get(self, url, **kwargs):
        if "token" in str(url):
            raise httpx.ReadTimeout(str(url))
        return httpx.Response(200, content=ONE, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    other = SPEC | {"name": "B", "url": "https://example.org/ok"}
    assert (
        run(tmp_path, monkeypatch, [SPEC, other], {"stocks": [STOCK, "SZ.000001"]}) == 2
    )
    data = json.loads(next(tmp_path.glob("runs/*/report.json")).read_text())
    assert sorted(data["source_status"].values()) == ["failure", "success"]
    assert len(data["events"]) == 1 and data["uncovered"] == ["SZ.000001"]


@pytest.mark.parametrize("watch", [{"funds": ["F.000010"]}, {"stocks": ["SZ.000001"]}])
def test_missing_no_request(tmp_path, monkeypatch, watch):
    assert run(tmp_path, monkeypatch, [SPEC], watch) == 2
    assert "未发现相关公告" not in next(tmp_path.glob("runs/*/report.md")).read_text()


def test_directory_lock(tmp_path, monkeypatch):
    with FileLock(tmp_path / ".run.lock"):
        assert run(tmp_path, monkeypatch, [SPEC]) == 1


def test_replay(tmp_path, monkeypatch):
    assert (
        run(
            tmp_path,
            monkeypatch,
            [{"kind": "jsonl", "path": str(ROOT / "examples/demo/notices.jsonl")}],
        )
        == 0
    )
    md = next(tmp_path.glob("runs/*/report.md")).read_text()
    assert "离线演示" not in md and "更正" in md


def test_bounded_subscriptions(tmp_path, monkeypatch):
    running = peak = 0
    requests = []

    async def get(self, url, **kwargs):
        nonlocal running, peak
        requests.append(url)
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0)
        running -= 1
        return httpx.Response(200, content=ONE, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    sources = [
        SPEC | {"name": str(i), "url": f"https://example.org/{i}"} for i in range(6)
    ]
    sources.append(SPEC | {"stock_id": "SZ.000002"})
    assert run(tmp_path, monkeypatch, sources) == 0
    assert peak == 3 and len(requests) == 6
    result = json.loads(next(tmp_path.glob("runs/*/report.json")).read_text())
    assert len(result["events"]) == 1 and len(result["events"][0]["origins"]) == 6


def test_failure_preserves_previous_report(tmp_path, monkeypatch):
    assert (
        run(
            tmp_path,
            monkeypatch,
            [{"kind": "jsonl", "path": str(ROOT / "examples/demo/notices.jsonl")}],
        )
        == 0
    )
    path = next(tmp_path.glob("runs/*/report.json"))
    before = path.read_bytes()
    assert run(tmp_path, monkeypatch, [{"kind": "jsonl", "path": "missing.jsonl"}]) == 3
    assert (
        path.read_bytes() == before
        and len(list(tmp_path.glob("runs/*/report.json"))) == 1
    )


@pytest.mark.parametrize(
    "day,status", [(b"17 Oct", "failure"), (b"19 Oct", "partial_failure")]
)
def test_truncated_response_is_not_healthy(day, status):
    data = ONE.replace(b"19 Oct", day).split(b"</channel>")[0] + b"<item><title>Oops"
    assert feed(lambda r: httpx.Response(200, content=data)).status == status


def test_undated_entry_is_not_healthy_empty():
    data = ONE.replace(b"Mon, 19 Oct 2026 13:00:00 +0800", b"missing")
    assert feed(lambda r: httpx.Response(200, content=data)).status == "failure"
