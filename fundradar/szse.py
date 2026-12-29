"""Shenzhen Exchange listed-company disclosure feed and original PDF links."""

import asyncio
import re
from datetime import datetime

import httpx

from .models import SHANGHAI, Batch, Notice

ENDPOINT = "https://www.szse.cn/api/disc/announcement/annList"
PAGE = "https://www.szse.cn/disclosure/listed/notice/index.html"
DOWNLOAD = "https://disc.static.szse.cn/download"
PATH = re.compile(
    r"/disc/disk[0-9]+/finalpage/[0-9]{4}-[0-9]{2}-[0-9]{2}/[a-zA-Z0-9_-]+\.[pP][dD][fF]"
)


def _notice(row, stock):
    if (
        not isinstance(row["secCode"], list)
        or stock[3:] not in row["secCode"]
        or not PATH.fullmatch(row["attachPath"])
        or row["attachFormat"].upper() != "PDF"
        or not re.fullmatch("[1-9][0-9]*", str(row["annId"]))
    ):
        raise ValueError
    stamp = datetime.strptime(row["publishTime"], "%Y-%m-%d %H:%M:%S").replace(
        tzinfo=SHANGHAI
    )
    return Notice(
        source="szse:" + stock,
        id=str(row["annId"]),
        stock_id=stock,
        title=row["title"],
        published_at=stamp,
        source_date=stamp.date(),
        url=DOWNLOAD + row["attachPath"],
    )


async def fetch_szse(
    stock_id: str, since: datetime, until: datetime, client: httpx.AsyncClient
) -> Batch:
    batch = Batch(source="szse:" + stock_id, coverage={stock_id}, status="failure")
    if not re.fullmatch(r"SZ\.(?:00|30)[0-9]{4}", stock_id):
        batch.errors = ["深交所来源仅支持深市 A 股"]
        return batch
    params = {
        "seDate": [d.astimezone(SHANGHAI).date().isoformat() for d in (since, until)],
        "stock": [stock_id[3:]],
        "channelCode": ["listedNotice_disc"],
        "pageSize": 25,
        "pageNum": 1,
    }
    try:
        async with asyncio.timeout(25):
            resp = await client.post(
                ENDPOINT, headers={"Referer": PAGE}, json=params, follow_redirects=False
            )
            resp.raise_for_status()
            data = resp.json()
            items, total = data["data"], data["announceCount"]
            if (
                not isinstance(items, list)
                or type(total) is not int
                or total < len(items)
                or len(items) > 25
            ):
                raise ValueError
    except (TimeoutError, httpx.HTTPError, ValueError, KeyError, TypeError):
        batch.errors = ["深交所请求失败或返回格式异常"]
        return batch
    for row in items:
        try:
            batch.items.append(_notice(row, stock_id))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    if total > len(items):
        batch.errors.append(f"仅获取 {len(items)}/{total} 条，请缩短窗口或核对原站")
    if len(batch.items) < len(items):
        batch.errors.append(
            f"有 {len(items) - len(batch.items)} 条代码、时间或 PDF 链接无效"
        )
    if batch.errors:
        batch.status = "partial_failure" if batch.items else "failure"
    else:
        batch.status = "success" if batch.items else "empty"
    return batch
