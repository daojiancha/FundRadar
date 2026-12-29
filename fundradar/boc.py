"""Optional issuer source for Bank of China's A-share disclosures."""

import asyncio
import re
from datetime import datetime, timedelta

import httpx
from bs4 import BeautifulSoup

from .models import SHANGHAI, Batch, Notice

INDEX = "https://www.boc.cn/investor/ir5/"
STOCK = "SH.601988"
SOURCE = "boc:" + STOCK
PDF = re.compile(
    r"https://pic\.bankofchina\.com/bocappd/report/[0-9]{6}/P[0-9]+\.pdf", re.IGNORECASE
)


async def _page(client, url):
    async with (
        asyncio.timeout(18),
        client.stream("GET", url, follow_redirects=False) as resp,
    ):
        resp.raise_for_status()
        data = bytearray()
        async for chunk in resp.aiter_bytes():
            data.extend(chunk)
            if len(data) > 1_500_000:
                raise ValueError
    return BeautifulSoup(data.decode("utf-8"), "html.parser")


async def fetch_boc(
    since: datetime, until: datetime, client: httpx.AsyncClient
) -> Batch:
    batch = Batch(source=SOURCE, coverage={STOCK}, status="failure")
    try:
        listing = await _page(client, INDEX)
        rows = listing.select('li a[href^="./20"]')
        if not rows:
            raise ValueError
        oldest = until
        for row in rows:
            path = row["href"]
            if not re.fullmatch(r"\./[0-9]{6}/t[0-9]{8}_[0-9]+\.html", path):
                raise ValueError
            day = row.parent.select_one("span").get_text(strip=True).strip("[] ")
            # Day-only listings become eligible the following local midnight.
            eligible = datetime.strptime(day, "%Y-%m-%d").replace(
                tzinfo=SHANGHAI
            ) + timedelta(days=1)
            oldest = min(oldest, eligible)
            if not since <= eligible < until:
                continue
            if len(batch.items) >= 5:
                batch.errors.append("本轮只核对前五份发行人公告")
                break
            title = row.get_text(strip=True)
            await asyncio.sleep(1)
            detail = await _page(client, INDEX + path[2:])
            if (
                detail.select_one("h2.title").get_text(strip=True) != title
                or detail.select_one(".con_time").get_text(strip=True) != day
            ):
                raise ValueError
            (url,) = [
                a["href"]
                for a in detail.select(".trs_editor_view a[href]")
                if PDF.fullmatch(a["href"])
            ]
            batch.items.append(
                Notice(
                    id=path[2:],
                    source=SOURCE,
                    title=title,
                    stock_id=STOCK,
                    published_at=eligible,
                    source_date=day,
                    url=url,
                )
            )
        if oldest > since:
            batch.errors.append("发行人首页未覆盖完整时间窗")
    except (AttributeError, ValueError, KeyError, TimeoutError, httpx.HTTPError):
        batch.errors.append("中国银行公告页请求失败或标题、日期、附件链接无法核对")
    if batch.errors:
        batch.status = "partial_failure" if batch.items else "failure"
    else:
        batch.status = "success" if batch.items else "empty"
    return batch
