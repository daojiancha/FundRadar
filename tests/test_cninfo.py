import asyncio
import json
import sys
from datetime import datetime, timedelta

import httpx
import pytest

from fundradar.cli import main
from fundradar.cninfo import fetch_cninfo, normalize_cninfo
from fundradar.sse import fetch_sse

END = datetime.fromisoformat("2026-10-31T08:00:00+08:00")
START = END - timedelta(hours=24)
SZ = "SZ.000002"
SH = "SH.600519"
CN = {
    "代码": "000002",
    "简称": "示例",
    "公告标题": "董事会决议",
    "公告时间": "2026-10-30 18:00:00",
    "公告链接": "https://www.cninfo.com.cn/new/disclosure/detail?stockCode=000002&announcementId=123",
}
ROW = {
    "SECURITY_CODE": "600519",
    "ADDDATE": "2026-10-30 18:31:32",
    "SSEDATE": "2026-10-31",
    "TITLE": "测试季度报告",
    "URL": "/disclosure/listedinfo/announcement/c/new/2026-10-31/600519_20261031_TEST.pdf",
}


def test_cninfo_shape():
    batch = normalize_cninfo([CN], SZ)
    assert batch.status == "success"
    n = batch.items[0]
    assert n.id == "123" and n.stock_id == SZ and n.body is None
    assert n.published_at.isoformat() == "2026-10-30T10:00:00+00:00"
    assert normalize_cninfo([], SZ).status == "empty"


@pytest.mark.parametrize(
    "bad",
    [
        {"公告时间": "2026-10-30"},
        {"代码": "000001"},
        {"公告链接": "https://cninfo.com.cn.example.org/?announcementId=123"},
        {"公告链接": "https://www.cninfo.com.cn/"},
        {"公告链接": "https://www.cninfo.com.cn/?stockCode=600519&announcementId=1"},
        {"公告链接": "http://www.cninfo.com.cn/?announcementId=1"},
        {"公告标题": None},
    ],
)
def test_cninfo_invalid(bad):
    assert normalize_cninfo([CN, CN | bad], SZ).status == "partial_failure"
    assert normalize_cninfo([CN | bad, {}], SZ).status == "failure"


def test_gate():
    batch = asyncio.run(fetch_cninfo(SZ, START, END))
    assert batch.status == "failure" and "未启用" in batch.errors[0]
    assert "akshare" not in sys.modules


def sse(handler):
    async def do():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await fetch_sse(SH, START, END, client)

    return asyncio.run(do())


def page(rows, total=None):
    data = {
        "pageHelp": {
            "pageNo": 1,
            "total": len(rows) if total is None else total,
            "data": rows,
        }
    }
    return httpx.Response(200, text="report(" + json.dumps(data) + ")")


def test_sse_contract():
    def handler(req):
        assert req.url.scheme == "https" and req.url.host == "query.sse.com.cn"
        assert req.url.params["productId"] == "600519"
        assert req.url.params["beginDate"] == "2026-10-30"
        assert req.url.params["endDate"] >= "2026-11-01"
        return page([ROW])

    batch = sse(handler)
    assert batch.status == "success"
    n = batch.items[0]
    assert n.published_at.isoformat() == "2026-10-30T10:31:32+00:00"
    assert str(n.source_date) == "2026-10-31" and n.body is None
    assert n.url.host == "www.sse.com.cn"
    assert sse(lambda r: page([])).status == "empty"


@pytest.mark.parametrize(
    "bad",
    [
        {"SECURITY_CODE": "600001"},
        {"ADDDATE": "2026-10-30"},
        {"URL": "//external.org/other"},
        {"SSEDATE": None},
        {"URL": "/disclosure/../bad.pdf"},
    ],
)
def test_sse_mixed(bad):
    batch = sse(lambda r: page([ROW, ROW | bad]))
    assert batch.status == "partial_failure" and len(batch.items) == 1
    assert sse(lambda r: page([ROW | bad])).status == "failure"


def test_sse_outages():
    def timeout(request):
        raise httpx.ReadTimeout("timeout")

    assert sse(timeout).status == "failure"
    assert (
        sse(lambda r: httpx.Response(200, text='report({"success":"false"})')).status
        == "failure"
    )
    assert sse(lambda r: page([ROW], 100)).status == "partial_failure"
    assert (
        sse(lambda r: httpx.Response(200, text="report({});alert(1)")).status
        == "failure"
    )


def test_explicit_opt_in(tmp_path, monkeypatch):
    cfg = tmp_path / "c.json"
    cfg.write_text(
        json.dumps({"watch": {"stocks": [SH]}, "sources": [{"kind": "cninfo"}]})
    )
    monkeypatch.setattr(
        sys, "argv", ["fundradar", "run", "--config", str(cfg), "--out", str(tmp_path)]
    )
    assert main() == 3
    assert "未启用" in next(tmp_path.glob("runs/*/diagnostics.json")).read_text()


def test_real_title_semantics():
    from fundradar.events import classify

    assert classify("关于签订募集资金专户存储监管协议的公告") == "其他"
    assert classify("收到监管函的公告") == "监管"


def test_issuer_run_dates(tmp_path, monkeypatch):
    cfg = tmp_path / "live.json"
    cfg.write_text(
        json.dumps(
            {"watch": {"stocks": [SH]}, "sources": [{"kind": "sse", "stock_id": SH}]}
        )
    )

    async def get(self, url, **kwargs):
        response = page([ROW, ROW | {"ADDDATE": "2026-10-31 08:00:00"}])
        response.request = httpx.Request("GET", url)
        return response

    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "fundradar",
            "run",
            "--config",
            str(cfg),
            "--out",
            str(tmp_path),
            "--as-of",
            END.isoformat(),
        ],
    )
    assert main() == 0
    md = next(tmp_path.glob("runs/*/report.md")).read_text()
    assert "10-30 18:31" in md and "2026-10-31" in md and "仅标题" in md
    assert "未配置基金" in md
    data = json.loads(next(tmp_path.glob("runs/*/report.json")).read_text())
    assert len(data["events"]) == 1 and data["counts"]["outside_window"] == 1


def test_invalid_market_code():
    bad = CN | {"代码": "000002"}
    assert normalize_cninfo([bad], "SH.000002").status == "failure"


def test_sse_date_per_origin():
    from fundradar.events import select
    from fundradar.models import ExposureIndex
    from fundradar.report import build_report, render

    index = ExposureIndex(
        targets={SH}, direct={SH}, by_stock={}, missing_funds=[], warnings=[]
    )
    n = sse(lambda r: page([ROW])).items[0]
    manual = n.model_copy(update={"source": "jsonl", "source_date": None})
    report = build_report(select([n, manual], index, END, 24), index, END, 24)
    assert len(report.events) == 1
    assert report.events[0].origins[-1].source_date == n.source_date
    assert "公告日期" in render(report)
    imported = n.model_copy(update={"source": "jsonl"})
    single = build_report(select([imported], index, END, 24), index, END, 24)
    assert "上交所记录时间" not in render(single)


def test_extreme_timestamp_only_fails_one_row():
    bad = "0001-01-01 00:00:00"
    assert (
        sse(lambda r: page([ROW, ROW | {"ADDDATE": bad}])).status == "partial_failure"
    )
    assert (
        normalize_cninfo([CN, CN | {"公告时间": bad}], SZ).status == "partial_failure"
    )
