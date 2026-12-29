import asyncio
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest

from fundradar.holdings import build_index
from fundradar.models import Config
from fundradar.portfolio import parse_efunds, refresh

FUND = "F.110022"
NOW = datetime(2026, 12, 1, tzinfo=UTC)


def page():
    items = [
        {
            "norder": str(i),
            "mktcode": "XSHG",
            "symbol": f"{600000 + i}",
            "formatratio": "2.01",
        }
        for i in range(1, 11)
    ]
    group = {
        "type": "1",
        "typeName": "占基金资产净值前十名股票投资明细",
        "investInfoData": items,
        "totalRatio": "20.10",
    }
    return """var fundCode = "110022";
var assets_searchDate='2026-09-30'
var investList = """ + json.dumps([group])


def test_portfolio():
    rows = parse_efunds(page(), FUND, NOW)
    assert rows[0].weight_pct == Decimal("2.01")
    assert rows[0].observed and rows[0].disclosed_at == NOW
    assert rows[0].stock_id == "SH.600001" and len(rows) == 10


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("110022", "000001"),
        ("XSHG", "XHKG"),
        ("600002", "600001"),
        ("20.10", "50.10"),
        ("2026-09-30", "2027-03-31"),
        ("investList", "other"),
    ],
)
def test_reject_incomplete(old, new):
    with pytest.raises(ValueError):
        parse_efunds(page().replace(old, new), FUND, NOW)


def test_refresh_and_replay(monkeypatch, tmp_path):
    calls = []

    async def send(self, req):
        calls.append(req)
        assert str(req.url) == "https://www.efunds.com.cn/fund/110022.shtml"
        return httpx.Response(200, text=page() if len(calls) < 3 else "denied")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    cfg = Config(
        watch={"funds": [FUND]}, sync_efunds=[FUND], sources=[{"kind": "sse_watch"}]
    )

    def sync(live):
        return asyncio.run(refresh(cfg, tmp_path, live=live))

    rows, warnings = sync(True)
    assert len(rows) == 10 and not warnings
    seen = rows[0].disclosed_at
    assert build_index(cfg, rows, seen - timedelta(seconds=1)).missing_funds == [FUND]
    assert sync(True) == (rows, [])
    assert sync(False) == (rows, [])
    cached, warnings = sync(True)
    assert cached == rows and warnings and len(calls) == 3
