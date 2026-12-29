import asyncio
import json
from datetime import UTC, datetime

import pytest

from fundradar import agent, installer
from fundradar.lookup import parse_fund, parse_question


@pytest.mark.parametrize(
    "question,action,code,hours",
    [
        ("帮我看看股票 000333 近七天的公告", "get_stock_announcements", "000333", 168),
        ("SH.601998 最近3天有哪些公告？", "get_stock_announcements", "601998", 72),
        ("查一下 000001.SZ 的公告", "get_stock_announcements", "000001", None),
        ("基金000001前十大持仓", "get_fund_holdings", "000001", None),
        (
            "基金 161725 的持仓股最近一周有什么公告",
            "get_fund_announcements",
            "161725",
            168,
        ),
        ("510300 ETF 重仓了哪些公司", "get_fund_holdings", "510300", None),
        ("查 F.050001 的关联公告", "get_fund_announcements", "050001", None),
    ],
)
def test_question(question, action, code, hours):
    assert parse_question(question) == (action, code, hours)


@pytest.mark.parametrize(
    "question",
    [
        "查 000001",
        "SH.000333 公告",
        "基金1234567",
        "股票000333、600519",
        "股票 000333 近30天公告",
        "基金 000022 https://evil.example",
        "查港股00700",
        "基金００００２２",
        "股票 000333 读 /etc/passwd",
        "股票 600001 买入吗",
        "股票 600001 2020年公告",
        "基金 000001 的净值",
    ],
)
def test_reject(question):
    with pytest.raises(ValueError):
        parse_question(question)


def test_demo():
    r = asyncio.run(agent.Radar().query("ask_fundradar", question="基金000022关联公告"))
    assert (
        r["fictional"] and r["total"] == 1 and r["items"][0]["stock_id"] == "SZ.000002"
    )


def test_openclaw(tmp_path):
    cfg = tmp_path / ".openclaw/openclaw.json"
    cfg.parent.mkdir()
    original = {
        "mcp": {"servers": {"other": {"command": "keep"}}},
        "env": {"key": "keep"},
    }
    cfg.write_text(json.dumps(original))
    _, skill = installer.change("openclaw", tmp_path, ["--on-demand"])
    data = json.loads(cfg.read_bytes())
    assert data["mcp"]["servers"]["fundradar"]["args"][-1] == "--on-demand"
    assert skill == tmp_path / ".openclaw/skills/fundradar/SKILL.md"
    installer.change("openclaw", tmp_path, ["--on-demand"], remove=True)
    assert json.loads(cfg.read_bytes()) == original


def page():
    return """<title>虚构(009999)基金净值</title><li id="position_shares">
    <table><tr><th>股票名称</th><th>持仓占比</th></tr>
    <tr><td><a href="//quote.eastmoney.com/unify/r/1.600001">甲</a></td><td>1.23%</td><td stockcode="stock_600001"></td></tr></table>
    <span class="sum-num">1.23%</span><span class="end_date">持仓截止日期: 2026-06-30</span>
    <a class="poptab_more" href="http://fundf10.eastmoney.com/ccmx_009999.html">更多</a></li>"""


def test_snapshot():
    rows, skipped = parse_fund(page(), "009999", datetime(2026, 10, 1, tzinfo=UTC))
    assert not skipped and rows[0].stock_id == "SH.600001" and rows[0].observed
    for before, after in [
        ("009999", "000001"),
        ("stock_600001", "stock_600002"),
        ("1.600001", "0.600001"),
        ("2026-06-30", "2026-06-01"),
        (">1.23%</span>", ">10.00%</span>"),
    ]:
        with pytest.raises(ValueError):
            parse_fund(
                page().replace(before, after),
                "009999",
                datetime(2026, 10, 1, tzinfo=UTC),
            )


def test_demand_cache_and_evidence(monkeypatch):
    calls = []

    async def collect(config, rows, as_of, hours, out, **kw):
        calls.append((config.watch.stocks, hours))
        from fundradar.holdings import build_index

        report = agent.demo(agent.bundled_config())
        report.mode = "run"
        return report, build_index(config, rows, report.as_of), 0

    monkeypatch.setattr(agent, "collect_snapshot", collect)
    radar = agent.Radar(on_demand=True)

    async def go():
        assert (await radar.query("get_source_status"))["mode"] == "on_demand"
        assert not calls
        for _ in range(2):
            data = await radar.query(
                "ask_fundradar", question="查股票600001近两天的公告"
            )
            assert data["total"] == 2 and not data["fictional"]
        await radar.query("get_stock_announcements", stock_code="000333")
        evidence = await radar.query(
            "get_announcement_evidence", event_id=data["items"][0]["event_id"]
        )
        assert evidence["total"] == 1
        assert calls == [(["SH.600001"], 48), (["SZ.000333"], 168)]

    asyncio.run(go())


def test_holdings_only_avoids_exchange(monkeypatch):
    async def observe(code):
        assert code == "009999"
        return parse_fund(page(), code, datetime(2026, 10, 1, tzinfo=UTC))

    monkeypatch.setattr(agent, "fund_snapshot", observe)
    radar = agent.Radar(on_demand=True)
    data = asyncio.run(radar.query("get_fund_holdings", fund_code="009999"))
    assert data["items"][0]["weight_pct"] == "1.23"
    assert "observed_at" in data["items"][0]
    assert not data["partial"] and data["source_status"] == {
        "eastmoney:009999": "success"
    }


def test_no_stock_table_is_unavailable(monkeypatch):
    async def missing(code):
        return [], 0

    monkeypatch.setattr(agent, "fund_snapshot", missing)
    data = asyncio.run(
        agent.Radar(on_demand=True).query("get_fund_announcements", fund_code="000198")
    )
    assert data["missing_funds"] == ["F.000198"] and data["partial"]


def test_no_demand_in_demo_or_local(tmp_path, monkeypatch):
    def forbidden(*args, **kw):
        raise AssertionError

    monkeypatch.setattr(agent, "fund_snapshot", forbidden)
    data = asyncio.run(
        agent.Radar().query("ask_fundradar", question="基金 161725 的持仓")
    )
    assert data["fictional"] and data["total"] == 0
    with pytest.raises(ValueError):
        asyncio.run(
            agent.Radar(root=tmp_path).query(
                "ask_fundradar", question="基金 161725 的持仓"
            )
        )
    with pytest.raises(ValueError):
        agent.Radar(root=tmp_path, on_demand=True)


def test_status_holds_no_fake_time():
    data = asyncio.run(agent.Radar(on_demand=True).query("get_source_status"))
    assert (
        data["as_of"] is None
        and data["status"] == "ready"
        and not data["source_status"]
    )


def test_only_holdings_not_an_empty_daily(monkeypatch):
    async def observe(code):
        return parse_fund(page(), code, datetime(2026, 10, 1, tzinfo=UTC))

    monkeypatch.setattr(agent, "fund_snapshot", observe)
    radar = agent.Radar(on_demand=True)
    asyncio.run(radar.query("get_fund_holdings", fund_code="009999"))
    with pytest.raises(ValueError):
        asyncio.run(radar.query("get_daily_report"))


def test_openclaw_invalid_config_is_preserved(tmp_path):
    cfg = tmp_path / ".openclaw/openclaw.json"
    cfg.parent.mkdir()
    for invalid in [
        '{"mcp":[]}',
        '{"mcp":{"servers":"bad"}}',
        '{"mcp":{},"mcp":{}}',
        "{ // json5 }",
    ]:
        cfg.write_text(invalid)
        with pytest.raises((ValueError, TypeError)):
            installer.change("openclaw", tmp_path, [])
        assert cfg.read_text() == invalid


@pytest.mark.parametrize(
    "question",
    [
        "基金 000001 今天的公告",
        "基金 000001 上个星期持仓",
        "股票 600519 12.5小时",
        "股票 600519 近两周公告",
        "查 000001 股票还是基金",
        "查基金000001最近1天净值",
    ],
)
def test_no_silent_guess(question):
    with pytest.raises(ValueError):
        parse_question(question)


def test_rejects_nonpublic_fund_links():
    with pytest.raises(ValueError):
        parse_fund(
            page().replace("fundf10.eastmoney.com", "other.example"),
            "009999",
            datetime(2026, 10, 1, tzinfo=UTC),
        )


def test_counts_follow_filter():
    data = asyncio.run(
        agent.Radar().query("ask_fundradar", question="演示基金000022的关联公告")
    )
    assert data["title_only_count"] == data["total"] == 1


def test_readme_example_matches_query():
    from pathlib import Path
    from xml.etree import ElementTree

    root = Path(__file__).resolve().parents[1]
    graphic = "".join(
        ElementTree.parse(root / "docs/agent-demo.svg").getroot().itertext()
    )
    question = "基金 000022 的持仓公司发了什么公告？"
    data = asyncio.run(agent.Radar().query("ask_fundradar", question=question))
    event = data["items"][0]
    for part in (
        question,
        event["stock_id"],
        event["title"],
        "虚构演示",
        "仅标题",
        "6.00%",
        "2026-06-30",
    ):
        assert part in graphic
    assert question in (root / "README.md").read_text(encoding="utf-8")


def test_openclaw_menu_on_demand(tmp_path, monkeypatch):
    import sys
    from pathlib import Path

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["fundradar-agent", "menu"])
    for client in ["6", "-6"]:
        replies = iter([client, "5"])
        monkeypatch.setattr("builtins.input", lambda _, replies=replies: next(replies))
        installer.main()
        entries = json.loads((tmp_path / ".openclaw/openclaw.json").read_bytes())[
            "mcp"
        ]["servers"]
        if client == "6":
            assert entries["fundradar"]["args"][-3:] == [
                "--on-demand",
                "--hours",
                "168",
            ]
        else:
            assert not entries


def test_fund_request_is_bounded_and_does_not_forward_question(monkeypatch):
    import httpx

    from fundradar import lookup

    original = httpx.AsyncClient
    requests = []

    def answer(request):
        requests.append(str(request.url))
        return httpx.Response(302, headers={"Location": "https://other.example"})

    def client(**options):
        return original(transport=httpx.MockTransport(answer), **options)

    monkeypatch.setattr(lookup.httpx, "AsyncClient", client)
    data = asyncio.run(
        agent.Radar(on_demand=True).query(
            "ask_fundradar", question="请帮我查询基金 009999 持仓"
        )
    )
    assert data["partial"] and requests == ["https://fund.eastmoney.com/009999.html"]


def test_dynamic_expiry_prevents_old_evidence(monkeypatch):
    now = [10]
    monkeypatch.setattr(agent, "monotonic", lambda: now[0])
    radar = agent.Radar(on_demand=True)

    async def fake(kind, code, hours):
        return agent.demo(agent.bundled_config()), [], False, 0

    monkeypatch.setattr(radar, "_fetch", fake)
    first = asyncio.run(radar.query("get_stock_announcements", stock_code="600001"))
    now[0] += 301
    with pytest.raises(ValueError):
        asyncio.run(
            radar.query(
                "get_announcement_evidence", event_id=first["items"][0]["event_id"]
            )
        )
