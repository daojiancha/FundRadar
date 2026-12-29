import asyncio
from datetime import UTC, datetime

import httpx
import pytest

from fundradar.portfolio import refresh
from fundradar.studio import Settings

FORM = """<form id="fundPortfolioForm" action="/fund/portfolio.json" method="post">
<input name="fundCode" value="050001">
<select name="year"><option value="2026">2026年</option></select>
<select name="quarter"><option value="3" selected>第3季度</option></select></form>"""


def table():
    return {
        "retCode": "0",
        "data": {
            "stockGroupList": [
                {
                    "classification": " 行业投资合计",
                    "ratioInNv": "66.00",
                    "marketValue": "660,000.00",
                }
            ],
            "stockDetailList": [
                {
                    "stockCode": f"{i:06}",
                    "stockName": "例",
                    "marketValue": "40,000.00",
                    "ratioInNv": "4.00",
                }
                for i in range(1, 11)
            ],
        },
    }


@pytest.mark.parametrize(
    "error", ["code", "weight", "value", "count", "bad_quarter", "status", ""]
)
def test_bosera(tmp_path, monkeypatch, error):
    data = table()
    first = data["data"]["stockDetailList"][0]
    if error == "weight":
        first["ratioInNv"] = "6.00"
    if error == "value":
        first["marketValue"] = "440,000.00"
    if error == "count":
        data["data"]["stockDetailList"].pop()
    if error == "status":
        data["retCode"] = "1"
    calls = []

    async def send(self, req):
        calls.append(req)
        assert req.url.host == "www.bosera.com"
        if req.method == "GET":
            html = FORM.replace("050001", "050002") if error == "code" else FORM
            if error == "bad_quarter":
                html = html.replace('value="3"', 'value="5"')
            return httpx.Response(200, text=html)
        assert req.url.path == "/fund/portfolio.json"
        assert req.content == b"fundCode=050001&year=2026&quarter=3"
        return httpx.Response(200, json=data)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    cfg = Settings(stocks=[], bosera=["F.050001"]).config()
    rows, errors = asyncio.run(refresh(cfg, tmp_path, live=True))
    if error:
        assert not rows and errors
        return
    assert len(rows) == 10 and not errors
    assert rows[0].fund_id == "F.050001" and str(rows[0].period_end) == "2026-09-30"
    assert rows[0].disclosed_at <= datetime.now(UTC)
    assert (
        asyncio.run(refresh(cfg, tmp_path, live=False))[0] == rows and len(calls) == 2
    )
    assert not asyncio.run(
        refresh(Settings(funds=["F.050001"]).config(), tmp_path, live=False)
    )[0]
    with pytest.raises(ValueError):
        Settings(funds=["F.050001"], bosera=["F.050001"]).config()
