import asyncio
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest

from fundradar.models import Config
from fundradar.pipeline import run
from fundradar.portfolio import parse_chinaamc, refresh
from fundradar.studio import Settings
from fundradar.szse import fetch_szse

NOW = datetime(2026, 10, 25, tzinfo=UTC)
STOCK = "SZ.000333"
PATH = "/disc/disk03/finalpage/2026-10-24/11111111-1111-1111-1111-111111111111.PDF"
ROW = {
    "annId": 123,
    "title": "测试公告",
    "publishTime": "2026-10-24 00:00:00",
    "attachPath": PATH,
    "secCode": ["000333"],
    "attachFormat": "PDF",
}


def result(page):
    async def go():
        def answer(req):
            assert req.method == "POST" and req.url.host == "www.szse.cn"
            assert json.loads(req.content)["stock"] == ["000333"]
            return httpx.Response(200, json=page)

        async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as client:
            return await fetch_szse(STOCK, NOW - timedelta(days=2), NOW, client)

    return asyncio.run(go())


def test_sz_notice():
    batch = result({"announceCount": 1, "data": [ROW]})
    assert batch.status == "success"
    (row,) = batch.items
    assert (
        row.id == "123" and row.published_at.isoformat() == "2026-10-23T16:00:00+00:00"
    )
    assert str(row.url) == "https://disc.static.szse.cn/download" + PATH
    assert result({"announceCount": 0, "data": []}).status == "empty"
    assert result({"announceCount": 27, "data": [ROW]}).status == "partial_failure"


@pytest.mark.parametrize(
    "change",
    [
        {"secCode": ["000001"]},
        {"attachPath": "/../data.pdf"},
        {"annId": True},
        {"publishTime": "2026-10-24"},
        {"attachFormat": "zip"},
        {"attachPath": PATH + "?redirect=1"},
    ],
)
def test_bad_notice(change):
    assert result({"announceCount": 1, "data": [ROW | change]}).status == "failure"


def html():
    def cells(*values):
        return (
            '<div class="li">'
            + "".join('<div class="item">' + v + "</div>" for v in values)
            + "</div>"
        )

    return (
        '<div id="codetext">（基金代码：000001）</div><div>前十股票持仓占净值比：30.00%</div>'
        '<div class="tit">前十股票<div>截止日期 2026-09-30</div></div><div id="p_echart3"></div><div class="ul">'
        + cells("股票代码", "股票简称", "占净值比（%）")
        + "".join(cells(f"{i:06}", "甲", "3.00") for i in range(10, 20))
        + "</div>"
    )


def test_second_manager():
    rows = parse_chinaamc(html(), "F.000001", NOW)
    assert len(rows) == 10 and rows[0].stock_id == "SZ.000010"
    assert rows[0].observed and rows[0].weight_pct == Decimal(3)
    assert rows[0].report_url.host == "www.chinaamc.com"


@pytest.mark.parametrize(
    "old,new",
    [
        ("000001", "000002"),
        ("000010", "000011"),
        ("000010", "900010"),
        ("30.00%", "34.00%"),
        ("股票代码", "债券代码"),
        ("2026-09-30", "2026-10-01"),
    ],
)
def test_bad_table(old, new):
    with pytest.raises(ValueError):
        parse_chinaamc(html().replace(old, new), "F.000001", NOW)


def test_no_manager_collision(tmp_path, monkeypatch):
    with pytest.raises(ValueError):
        Settings(funds=["F.000001"], chinaamc=["F.000001"]).config()

    async def send(self, req):
        assert req.url.host == "www.chinaamc.com"
        return httpx.Response(200, content=html().encode("gb18030"))

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    cfg = Settings(stocks=[STOCK], chinaamc=["F.000001"]).config()
    rows, issues = asyncio.run(refresh(cfg, tmp_path, live=True))
    assert len(rows) == 10 and not issues
    cfg2 = Settings(funds=["F.000001"]).config()
    assert asyncio.run(refresh(cfg2, tmp_path, live=False)) == ([], [])


def test_watch_and_select(tmp_path, monkeypatch):
    async def send(self, req):
        assert req.url.host == "www.szse.cn"
        return httpx.Response(200, json={"announceCount": 1, "data": [ROW]})

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    cfg = Settings(stocks=[STOCK], hours=72).config()
    path = tmp_path / "cfg.json"
    path.write_text(cfg.model_dump_json())
    code, folder = asyncio.run(run(path, NOW, None, tmp_path))
    assert code == 0 and "深交所" in (folder / "report.md").read_text()
    assert (
        json.loads((folder / "report.json").read_text())["events"][0]["stock_id"]
        == STOCK
    )
    with pytest.raises(ValueError):
        Config(watch=cfg.watch, sources=[{"kind": "szse", "stock_id": "SH.600001"}])


def test_boc_issuer_and_date(tmp_path, monkeypatch):
    link = "https://pic.bankofchina.com/bocappd/report/202610/P020261024123456.pdf"

    async def send(self, req):
        if req.url.path.endswith("/ir5/"):
            html = '<li><a href="./202610/t20261024_1234.html">测试公告</a><span>[ 2026-10-24 ]</span></li><li><a href="./202609/t20260920_1234.html">旧公告</a><span>[ 2026-09-20 ]</span></li>'
        else:
            html = f'<h2 class="title">测试公告</h2><p class="con_time">2026-10-24</p><div class="trs_editor_view"><a href="{link}">附件</a></div>'
        return httpx.Response(200, text=html)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    cfg = Config(watch={"stocks": ["SH.601988"]}, sources=[{"kind": "boc"}])
    path = tmp_path / "boc.json"
    path.write_text(cfg.model_dump_json())
    code, folder = asyncio.run(run(path, NOW, 24, tmp_path))
    assert code == 0
    (row,) = json.loads((folder / "report.json").read_text())["events"]
    assert row["url"] == link and row["source_date"] == "2026-10-24"
    assert "次日" in (folder / "report.md").read_text()
