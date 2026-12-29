import asyncio
from datetime import datetime, timedelta

import httpx
import pytest

from fundradar import documents
from fundradar.models import SHANGHAI, Event, Selection


@pytest.mark.parametrize(
    "case",
    [
        "valid",
        "date",
        "title",
        "duplicate",
        "external",
        "wrong_code",
        "wrong_text",
        "early",
        "no_opt",
    ],
)
def test_citic_matching(case, monkeypatch):
    stamp = datetime(2026, 12, 24, 16, tzinfo=SHANGHAI)
    path = "/disclosure/listedinfo/announcement/c/new/2026-12-25/601998_test.pdf"
    event = Event(
        stock_id="SH.601998",
        title="中信银行测试公告",
        source="sse:SH.601998",
        id=path,
        url="https://www.sse.com.cn" + path,
        published_at=stamp,
        category="其他",
        event_key="x",
        member_keys=["x"],
        origins=[],
        conflict=False,
        direct=True,
        holdings=[],
    )
    sel = Selection(events=[event], counts={}, warnings=[])
    row = '<a role="A" href="../202612/P020261224001.pdf"><p class="gz_p1">2026-12-24</p><p class="gz_p2">中信银行测试公告</p></a>'
    if case == "duplicate":
        row += row.replace("001.pdf", "002.pdf")
    if case == "date":
        row = row.replace("12-24", "12-23")
    if case == "title":
        row = row.replace("测试", "其他")
    if case == "external":
        row = row.replace("../", "https://example.org/")
    calls = []

    async def send(self, req):
        calls.append(req.url)
        if req.url.host == "www.sse.com.cn":
            return httpx.Response(503)
        assert req.url.host == "www.citicbank.com"
        return httpx.Response(
            200, content=b"%PDF-1.7" if req.url.path.endswith(".pdf") else row.encode()
        )

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    text = "证券代码：601998。中信银行测试公告。"
    if case == "wrong_code":
        text = text.replace("601998", "601999")
    if case == "wrong_text":
        text = text.replace("测试", "一季报")
    monkeypatch.setattr(documents, "extract", lambda raw: text)
    cutoff = stamp + timedelta(hours=1 if case == "early" else 24)
    asyncio.run(
        documents.download(sel, issuer_cutoff=None if case == "no_opt" else cutoff)
    )
    assert event.pdf_text == (case == "valid")
    assert bool(event.issuer_pdf_url) == (case == "valid")
    assert event.url.host == "www.sse.com.cn"
    if case == "valid":
        assert event.issuer_pdf_url.host == "www.citicbank.com"
    if case in ("no_opt", "early"):
        assert len(calls) == 1


def test_boc_record_day_and_mirror_title(monkeypatch):
    from fundradar import issuer
    from fundradar.models import Batch, Notice

    stamp = datetime(2026, 12, 18, 17, tzinfo=SHANGHAI)
    path = "/disclosure/listedinfo/announcement/c/new/2026-12-19/601988_test.pdf"
    event = Event(
        stock_id="SH.601988",
        title="中国银行测试公告",
        source="sse:SH.601988",
        id=path,
        url="https://www.sse.com.cn" + path,
        published_at=stamp,
        source_date="2026-12-19",
        category="其他",
        event_key="test",
        member_keys=["test"],
        origins=[],
        conflict=False,
        direct=True,
        holdings=[],
    )
    link = "https://pic.bankofchina.com/bocappd/report/202612/P0202612180001.pdf"

    async def fetch(since, until, client):
        assert since == datetime(2026, 12, 19, tzinfo=SHANGHAI)
        item = Notice(
            id="issuer",
            stock_id=event.stock_id,
            title="中国银行 测试公告",
            source="boc:SH.601988",
            published_at=since,
            source_date="2026-12-18",
            url=link,
        )
        return Batch(
            source=item.source,
            coverage={event.stock_id},
            status="success",
            items=[item],
        )

    monkeypatch.setattr(issuer.boc, "fetch_boc", fetch)
    assert asyncio.run(
        issuer.matches(None, [event], stamp + timedelta(days=1), [])
    ) == {"test": link}
    event.title += "更正"
    assert (
        asyncio.run(issuer.matches(None, [event], stamp + timedelta(days=1), [])) == {}
    )
