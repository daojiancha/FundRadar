import asyncio
from datetime import date
from io import BytesIO
from zipfile import ZipFile

import pytest

from fundradar import agent, catalog


def run(coro):
    return asyncio.run(coro)


def test_demo_comparison():
    data = run(
        agent.Radar().query("compare_fund_holdings", fund_codes=["000011", "000022"])
    )
    assert data["fictional"] and not data["partial"]
    assert data["items"][0]["stock_id"] == "SZ.000002"
    assert data["pairs"][0]["jaccard_pct"] == "50.00"
    assert data["pairs"][0]["overlap_weight_pct"] == "6.00"
    assert len(data["items"][0]["holdings"]) == 2
    assert data == run(
        agent.Radar().query(
            "ask_fundradar", question="对比基金000011和000022的重仓股重合度"
        )
    )


@pytest.mark.parametrize(
    "codes",
    [
        [],
        ["000011"],
        ["000011", "000011"],
        ["000011", "基金"],
        ["000011", 22],
        ["000011", "000022", "000033", "000044", "000055", "000066"],
        "000011",
    ],
)
def test_codes(codes):
    with pytest.raises(ValueError):
        run(
            agent.Radar(on_demand=True).query("compare_fund_holdings", fund_codes=codes)
        )


def test_missing_is_not_zero():
    r = run(
        agent.Radar().query("compare_fund_holdings", fund_codes=["000011", "999999"])
    )
    assert r["partial"] and r["missing_funds"] == ["F.999999"]
    assert (
        r["pairs"][0]["jaccard_pct"] is None
        and r["pairs"][0]["overlap_weight_pct"] is None
    )


def test_different_period_is_not_compared(monkeypatch):
    radar = agent.Radar(on_demand=True)

    async def observe(code):
        _, rows, _ = await agent.Radar().snapshot()
        rows = [h for h in rows if h.fund_id == "F." + code]
        if code == "000022":
            rows[0].period_end = date(2026, 3, 31)
        return rows, 0

    monkeypatch.setattr(agent, "fund_snapshot", observe)
    r = run(radar.query("compare_fund_holdings", fund_codes=["000011", "000022"]))
    assert r["partial"] and r["pairs"][0]["reason"] == "different_period"
    assert not r["items"]


def test_catalog_parsers():
    raw = 'var r = [["000111","JC","虚构指数A","混合","CHINESE"]];'
    assert catalog.parse_funds(raw.encode()) == [("000111", "虚构指数A")]
    with pytest.raises(ValueError):
        catalog.parse_funds((raw + "alert(1)").encode())
    assert catalog.parse_sh(
        '_t.push({val:"600001",val2:"甲公司",val3:"abc"});'.encode()
    ) == [("600001", "甲公司")]
    xml = '<worksheet><sheetData><row><c r="E1"><is><t>A股代码</t></is></c><c r="F1"><is><t>A股简称</t></is></c></row><row><c r="E2"><is><t>000333</t></is></c><c r="F2"><is><t>美的集团</t></is></c></row></sheetData></worksheet>'

    def book(data):
        output = BytesIO()
        with ZipFile(output, "w") as z:
            z.writestr("xl/worksheets/sheet1.xml", data)
        return output.getvalue()

    assert catalog.parse_sz(book(xml)) == [("000333", "美的集团")]
    with pytest.raises(ValueError):
        catalog.parse_sz(book("<!DOCTYPE worksheet>" + xml))


@pytest.mark.parametrize(
    "question",
    [
        "美的集团最近七天有哪些公告？",
        "帮我查一下股票美的集团的公告",
        "股票 美的集团 近7天公告",
    ],
)
def test_name_resolution(monkeypatch, question):
    async def listing(source):
        return [("000333", "美的集团")] if source == "szse" else []

    monkeypatch.setattr(catalog, "download", listing)
    radar = agent.Radar(on_demand=True)

    async def fetch(kind, code, hours):
        assert (kind, code, hours) == ("stock", "000333", 168)
        return agent.demo(agent.bundled_config()), [], False, 0

    monkeypatch.setattr(radar, "_fetch", fetch)
    result = run(radar.query("ask_fundradar", question=question))
    assert result["matched_security"]["name"] == "美的集团"


def test_ambiguous_fund_never_fetches_holdings(monkeypatch):
    async def listing(source):
        return (
            [("110001", "虚构指数A"), ("110002", "虚构指数C")]
            if source == "eastmoney"
            else []
        )

    monkeypatch.setattr(catalog, "download", listing)
    result = run(
        agent.Radar(on_demand=True).query(
            "ask_fundradar", question="查询基金虚构指数的前十大持仓"
        )
    )
    assert result["status"] == "needs_selection" and len(result["items"]) == 2


def test_names_stay_offline():
    d = run(agent.Radar().query("ask_fundradar", question="乙公司最近有哪些公告"))
    assert d["fictional"] and d["total"] == 1
    with pytest.raises(ValueError):
        run(agent.Radar().query("search_securities", keyword="http://foo"))


def test_cache_incomplete_never_guesses(monkeypatch):
    requests = []

    async def listing(source):
        requests.append(source)
        return [("000333", "美的集团")] if source == "szse" else None

    monkeypatch.setattr(catalog, "download", listing)
    radar = agent.Radar(on_demand=True)
    for _ in range(2):
        data = run(radar.query("ask_fundradar", question="美的集团公告"))
        assert data["status"] == "source_unavailable" and data["partial"]
    assert len(requests) == 3


def test_no_stock_comparison():
    with pytest.raises(ValueError):
        run(agent.Radar().query("ask_fundradar", question="股票000011和000022的重合度"))


def test_three_funds_skip_incomplete(monkeypatch):
    async def observe(code):
        _, rows, _ = await agent.Radar().snapshot()
        if code == "000033":
            return [rows[0].model_copy(update={"fund_id": "F.000033"})], 1
        return [h for h in rows if h.fund_id == "F." + code], 0

    monkeypatch.setattr(agent, "fund_snapshot", observe)
    data = run(
        agent.Radar(on_demand=True).query(
            "compare_fund_holdings", fund_codes=["000011", "000022", "000033"]
        )
    )
    assert [p["reason"] for p in data["pairs"]] == [None, "incomplete", "incomplete"]


def test_directory_transient_failure(monkeypatch):
    import httpx

    attempts = []

    async def once(source):
        attempts.append(source)
        if len(attempts) == 1:
            req = httpx.Request("GET", catalog.URLS[source])
            httpx.Response(503, request=req).raise_for_status()
        return [("000333", "美的集团")]

    monkeypatch.setattr(catalog, "_once", once)
    assert run(catalog.download("szse")) == [("000333", "美的集团")]
    assert attempts == ["szse", "szse"]


def test_one_failed_fund_preserves_remaining_pair(monkeypatch):
    async def observe(code):
        if code == "000033":
            raise ValueError("invalid response")
        _, rows, _ = await agent.Radar().snapshot()
        return [h for h in rows if h.fund_id == "F." + code], 0

    monkeypatch.setattr(agent, "fund_snapshot", observe)
    data = run(
        agent.Radar(on_demand=True).query(
            "compare_fund_holdings", fund_codes=["000011", "000022", "000033"]
        )
    )
    assert data["missing_funds"] == ["F.000033"]
    assert [p["reason"] for p in data["pairs"]] == [None, "missing", "missing"]
