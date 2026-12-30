import asyncio

import pytest

from fundradar.agent import Radar


def test_demo_changes():
    for name, args in [
        ("get_fund_changes", {"fund_code": "000011"}),
        ("ask_fundradar", {"question": "基金000011最近两个季度重仓股变化"}),
    ]:
        r = asyncio.run(Radar().query(name, **args))
        assert r["fictional"] and not r["partial"]
        assert r["periods"] == ["2026-03-31", "2026-06-30"]
        assert r["counts"] == {"entered": 1, "exited": 1, "retained": 1}
        kept = next(item for item in r["items"] if item["status"] == "retained")
        assert kept["delta_pp"] == "1.50"
        assert all(item["delta_pp"] is None for item in r["items"] if item != kept)


def test_adjacent_and_identity():
    from fundradar import quarters

    def page(code="161725", older="2026-06-30"):
        return f'<table class="tc"><h3>测试({code})十大重仓股</h3><select id="tc_slt"><option value="2026-09-30">2026-09-30</option><option value="{older}">{older}</option></select></table>'

    assert quarters.periods(page(), "161725") == ["2026-06-30", "2026-09-30"]
    for wrong in [page("161726"), page(older="2026-03-31"), page(older="2026-09-30")]:
        with pytest.raises(ValueError):
            quarters.periods(wrong, "161725")


def test_sina_records():
    from fundradar import quarters

    def parse(rows):
        return quarters.records(
            {"result": {"status": {"code": 0}, "data": {"rs": rows}}}
        )

    rows = [
        {"symbol": str(600000 + i), "EXCHANGE": "CNSESH", "jzb": "7.05"}
        for i in range(10)
    ]
    assert len(parse(rows)) == 10
    for bad in [
        rows[:-1],
        rows + [rows[0]],
        rows[:9] + [rows[0]],
        [rows[0] | {"EXCHANGE": "CNSESZ"}, *rows[1:]],
        [rows[0] | {"jzb": "NaN"}, *rows[1:]],
        [rows[0] | {"jzb": "45"}, *rows[1:]],
    ]:
        with pytest.raises(ValueError):
            parse(bad)


@pytest.mark.parametrize(
    "q",
    [
        "股票000011季度变化",
        "基金000011和000022季度变化",
        "基金000011季度变化推荐买入",
        "基金000011去年季度变化",
    ],
)
def test_no_misreading(q):
    with pytest.raises(ValueError):
        asyncio.run(Radar().query("ask_fundradar", question=q))


def test_quarter_ui_disclosure(tmp_path, monkeypatch):
    from fundradar import quarters, studio

    async def wrong(code):
        raise ValueError

    monkeypatch.setattr(quarters, "snapshots", wrong)
    with pytest.raises(ValueError):
        asyncio.run(studio.execute(tmp_path, "quarters", {"fund_code": "161725"}))
    d = asyncio.run(
        studio.execute(tmp_path, "quarters", {"demo": True, "fund_code": "000011"})
    )
    assert d["counts"]["entered"] == 1 and d["fictional"]
    d = asyncio.run(
        studio.execute(tmp_path, "quarters", {"network": True, "fund_code": "161725"})
    )
    assert d["partial"] and d["items"] == []


def test_quarter_api_mismatch(monkeypatch):
    from fundradar import quarters

    async def fixture(client, url, limit):
        if "view/" in url:
            return (
                '<table class="tc"><h3>虚构(110001)十大重仓股</h3><select id="tc_slt"><option value="2025-03-31">2025-03-31</option><option value="2024-12-31">2024-12-31</option></select></table>'
            ).encode("gb18030")
        import json

        return json.dumps(
            {
                "result": {
                    "status": {"code": 0},
                    "data": {
                        "rs": [
                            {
                                "symbol": str(600000 + i),
                                "EXCHANGE": "CNSESH",
                                "jzb": "2.00",
                            }
                            for i in range(10)
                        ]
                    },
                }
            }
        ).encode()

    monkeypatch.setattr(quarters, "fetch", fixture)
    assert asyncio.run(quarters.query("110001", "on_demand"))["partial"]


@pytest.mark.parametrize(
    "ask",
    ["基金0000112重仓变化", "基金000011近22个季度变化", "基金000011 222222 持仓变化"],
)
def test_reject_ambiguous_window(ask):
    with pytest.raises(ValueError):
        asyncio.run(Radar().query("ask_fundradar", question=ask))


def test_no_network_in_local_or_fixed(tmp_path):
    from fundradar.studio import Settings

    for radar in (Radar(root=tmp_path), Radar(live=Settings())):
        with pytest.raises(ValueError):
            asyncio.run(radar.query("get_fund_changes", fund_code="161725"))
