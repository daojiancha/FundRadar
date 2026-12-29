"""Opt-in lookup of issuer copies for specific SSE records, without changing event IDs."""

import re
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta

import httpx

from . import boc
from .models import SHANGHAI

CITIC = "SH.601998"
DIRECTORY = "https://www.citicbank.com/about/investor/notice/ashare/"


def compact(text):
    return "".join(text.split())


def verify(event, text):
    first = compact(text.split("\f", 1)[0][:2000])
    if (
        not re.search(
            r"(?:证券|股票|A股)代码[：:]?" + event.stock_id[3:] + r"(?![0-9])", first
        )
        or compact(event.title) not in first
    ):
        raise ValueError("发行人附件首页代码或标题不符")


async def _citic(client, year):
    listing = await boc._page(client, DIRECTORY + f"{year}/")
    for row in listing.select('a[role="A"][href]'):
        path = row["href"]
        if not re.fullmatch(r"\.\./[0-9]{6}/P[0-9]+\.pdf", path):
            continue
        day = date.fromisoformat(row.select_one(".gz_p1").get_text(strip=True))
        if day.year == year and path[3:9] == day.strftime("%Y%m"):
            yield (
                day,
                compact(row.select_one(".gz_p2").get_text()),
                DIRECTORY + path[3:],
            )


async def matches(client, events, cutoff, warnings):
    # A day-only issuer entry cannot be attributed to an intraday run.
    if cutoff is None:
        return {}
    targets = {}
    for e in events:
        day = e.published_at.astimezone(SHANGHAI).date()
        if (
            e.stock_id in (CITIC, boc.STOCK)
            and e.source == "sse:" + e.stock_id
            and day < cutoff.astimezone(SHANGHAI).date()
        ):
            targets[e.event_key] = (e.stock_id, day, compact(e.title))
    rows = defaultdict(list)
    for stock in (CITIC, boc.STOCK):
        days = {day for code, day, _ in targets.values() if code == stock}
        if not days:
            continue
        try:
            if stock == CITIC:
                for year in sorted({d.year for d in days}):
                    async for day, title, url in _citic(client, year):
                        rows[stock, day, title].append(url)
            else:
                start = datetime.combine(min(days), time(), SHANGHAI) + timedelta(
                    days=1
                )
                batch = await boc.fetch_boc(start, cutoff, client)
                for item in batch.items:
                    rows[stock, item.source_date, compact(item.title)].append(
                        str(item.url)
                    )
                warnings.extend(batch.errors)
        except (httpx.HTTPError, TimeoutError, AttributeError, ValueError, KeyError):
            warnings.append(f"{stock} 发行人公告目录不可用")
    counts = Counter(targets.values())
    paired = {
        key: rows[t][0]
        for key, t in targets.items()
        if counts[t] == 1 and len(rows[t]) == 1
    }
    if len(paired) < len(targets):
        warnings.append("部分公告未能唯一匹配发行人目录，保留交易所入口")
    return paired
