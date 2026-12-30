"""Compare two consecutive top-ten lists. Missing weights are never zero-filled."""

import asyncio
import json
import re
import ssl
from datetime import date, datetime, timedelta
from decimal import Decimal

import httpx
from bs4 import BeautifulSoup

from .lookup import stock_id
from .models import SHANGHAI

BASE = "https://stock.finance.sina.com.cn/fundInfo/"
PAGE = BASE + "view/FundInfo_ZCGP.php?symbol="
API = BASE + "api/openapi.php/CaihuiFundInfoService.getStockTenHoldings?symbol="


def periods(html, code):
    doc = BeautifulSoup(html, "html.parser")
    (table,) = doc.select("table.tc")
    if not table.h3 or not table.h3.get_text(strip=True).endswith(
        f"({code})十大重仓股"
    ):
        raise ValueError("基金代码不符")
    options = table.select("#tc_slt option")[:2]
    newer, older = [
        x["value"] for x in options if x.get("value") == x.get_text(strip=True)
    ]
    if not re.fullmatch(r"20[0-9]{2}-(03-31|06-30|09-30|12-31)", newer):
        raise ValueError("无效报告期")
    end = date.fromisoformat(newer)
    if str(end.replace(month=end.month - 2, day=1) - timedelta(days=1)) != older:
        raise ValueError("报告期不相邻")
    return [older, newer]


def records(data):
    result = data["result"]
    entries = result["data"]["rs"]
    if result["status"]["code"] != 0 or len(entries) != 10:
        raise ValueError("前十持仓缺失")
    rows = {}
    for row in entries:
        identifier = stock_id(row["symbol"])
        raw = row["jzb"]
        if (
            row["EXCHANGE"] != "CNSE" + identifier[:2]
            or identifier in rows
            or not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,4})?", raw)
            or not 0 < Decimal(raw) <= 100
        ):
            raise ValueError("持仓代码或权重异常")
        rows[identifier] = Decimal(raw)
    if sum(rows.values()) > Decimal("100.10"):
        raise ValueError("权重合计异常")
    return rows


async def fetch(client, url, limit):
    async with client.stream("GET", url) as response:
        response.raise_for_status()
        buf = bytearray()
        async for part in response.aiter_bytes():
            buf.extend(part)
            if len(buf) > limit:
                raise ValueError("响应过大")
        return bytes(buf)


async def snapshots(code):
    async with (
        asyncio.timeout(36),
        httpx.AsyncClient(
            verify=ssl.create_default_context(), timeout=12, follow_redirects=False
        ) as client,
    ):
        html = (await fetch(client, PAGE + code, 500000)).decode("gb18030")
        dates = periods(html, code)
        if dates[1] > str(datetime.now(SHANGHAI).date()):
            raise ValueError("未来日期")
        urls = [API + code + "&date=" + d for d in dates]
        rows = [records(json.loads(await fetch(client, url, 100000))) for url in urls]
        table = BeautifulSoup(html, "html.parser").select_one("table.tc")
        shown = {}
        for tr in table.select("tr.f005"):
            cells = tr.find_all("td")
            ticker = stock_id(cells[1].get_text(strip=True))
            if not cells[8].select_one("a")["href"].endswith("#" + dates[1]):
                raise ValueError("报告期不一致")
            shown[ticker] = cells[4].get_text(strip=True)
        if shown != {key: f"{value:.2f}" for key, value in rows[1].items()}:
            raise ValueError("网页与明细不一致")
        return dates, urls, rows


async def query(code, mode):
    if (
        not isinstance(code, str)
        or not re.fullmatch("[0-9]{6}", code)
        or mode not in ("on_demand", "demo")
    ):
        raise ValueError("请使用按需模式及六位基金代码")
    demo = mode == "demo"
    data = {
        "tool": "get_fund_changes",
        "mode": mode,
        "fictional": demo,
        "fund_code": code,
        "source": None if demo else PAGE + code,
        "partial": True,
        "total": 0,
        "truncated": False,
        "items": [],
        "status": "unavailable",
        "warning": "无法核实相邻两季完整的沪深前十股票，不能推断持仓未变。",
    }
    if demo:
        if code != "000011":
            return data
        dates = ["2026-03-31", "2026-06-30"]
        urls = ["https://example.org/f11/q1", "https://example.org/f11/q2"]
        before = {"SZ.000002": Decimal("6.50"), "SH.600003": Decimal("3.40")}
        after = {"SZ.000002": Decimal("8.00"), "SH.600001": Decimal("4.00")}
    else:
        try:
            dates, urls, (before, after) = await snapshots(code)
        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            AttributeError,
            RecursionError,
            httpx.HTTPError,
            TimeoutError,
        ):
            return data
    items = []
    counts = {"entered": 0, "exited": 0, "retained": 0}
    for key in sorted(before.keys() | after.keys()):
        left, right = before.get(key), after.get(key)
        status = (
            "entered" if left is None else "exited" if right is None else "retained"
        )
        counts[status] += 1
        items.append(
            {
                "stock_id": key,
                "status": status,
                "before_pct": str(left) if left else None,
                "after_pct": str(right) if right else None,
                "delta_pp": str(right - left) if left and right else None,
            }
        )
    return data | {
        "items": items,
        "counts": counts,
        "partial": False,
        "status": "ok",
        "periods": dates,
        "urls": urls,
        "total": len(items),
        "observed_at": None if demo else datetime.now(SHANGHAI).isoformat(),
        "warning": "仅反映两期可见名单。进入、退出前十不代表买入或清仓，净值占比变化以百分点表示。",
    }
