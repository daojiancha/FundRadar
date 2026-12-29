"""Quarterly top-ten stock positions from the official Bosera product form."""

import asyncio
import json
import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup

from .models import Holding

BASE = "https://www.bosera.com/fund/"


def _period(html, code):
    doc = BeautifulSoup(html, "html.parser")
    (form,) = doc.select(
        'form#fundPortfolioForm[action="/fund/portfolio.json"][method="post"]'
    )
    (field,) = form.select('input[name="fundCode"]')
    if field["value"] != code:
        raise ValueError("博时基金代码不符")

    def selected(name):
        options = form.select(f'select[name="{name}"] option')
        (value,) = [o for o in options if o.has_attr("selected")] or options[:1]
        return value["value"]

    year, quarter = selected("year"), selected("quarter")
    if not re.fullmatch("20[0-9]{2}", year) or quarter not in ("1", "2", "3", "4"):
        raise ValueError("博时持仓期末异常")
    return year, quarter


def _money(value):
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)\.[0-9]{2}", value):
        raise ValueError
    return Decimal(value.replace(",", ""))


def _parse(data, fund, period, url):
    if data["retCode"] != "0":
        raise ValueError
    (group,) = [
        g
        for g in data["data"]["stockGroupList"]
        if g["classification"].strip() == "行业投资合计"
    ]
    total = _money(group["marketValue"])
    pct = Decimal(group["ratioInNv"])
    if not 0 < pct <= 100 or not total:
        raise ValueError
    seen = datetime.now(UTC)
    positions = []
    values = []
    for row in data["data"]["stockDetailList"]:
        code = row["stockCode"]
        if (
            not re.fullmatch(r"(?:6[0-9]|00|30)[0-9]{4}", code)
            or not row["stockName"].strip()
        ):
            raise ValueError
        value = _money(row["marketValue"])
        weight = Decimal(row["ratioInNv"])
        # Both percentages are rounded to two decimals. The stock and the
        # industry total must describe the same underlying net asset value.
        if value <= 0 or abs(weight - value / total * pct) > Decimal("0.011"):
            raise ValueError
        values.append(value)
        positions.append(
            Holding(
                fund_id=fund,
                period_end=period,
                observed=True,
                disclosed_at=seen,
                stock_id=("SH." if code.startswith("6") else "SZ.") + code,
                weight_pct=weight,
                scope="top10",
                report_url=url,
            )
        )
    if (
        len(positions) != 10
        or len({p.stock_id for p in positions}) != 10
        or sum(values) > total
        or values != sorted(values, reverse=True)
    ):
        raise ValueError
    return positions


async def observe(client, fund):
    async def fetch(method, url, **kwargs):
        async with (
            asyncio.timeout(20),
            client.stream(method, url, follow_redirects=False, **kwargs) as response,
        ):
            response.raise_for_status()
            buf = bytearray()
            async for part in response.aiter_bytes():
                buf.extend(part)
                if len(buf) > 1_500_000:
                    raise ValueError
            return buf.decode("utf-8")

    code = fund[2:]
    url = BASE + code + ".html"
    try:
        year, quarter = _period(await fetch("GET", url), code)
        await asyncio.sleep(1)
        payload = {"fundCode": code, "year": year, "quarter": quarter}
        raw = await fetch("POST", BASE + "portfolio.json", data=payload)
        period = year + "-" + ("03-31", "06-30", "09-30", "12-31")[int(quarter) - 1]
        return _parse(json.loads(raw), fund, period, url)
    except (AttributeError, KeyError, TypeError, InvalidOperation, ValueError) as exc:
        raise ValueError("博时持仓或期末无法核对") from exc
