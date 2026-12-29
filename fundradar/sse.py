"""Opt-in Shanghai Stock Exchange notices. JSONP is parsed, never evaluated."""

import asyncio
import json
import re
from datetime import date, datetime, timedelta

import httpx

from .models import SHANGHAI, Batch, Notice

ENDPOINT = "https://query.sse.com.cn/security/stock/queryCompanyBulletin.do"
PAGE = "https://www.sse.com.cn/disclosure/listedinfo/announcement/"


def _notice(row: dict, stock_id: str) -> Notice:
    path = row["URL"]
    if row["SECURITY_CODE"] != stock_id[3:] or not re.fullmatch(
        r"/disclosure/listedinfo/announcement/c/(?:new/)?[0-9-]+/[A-Za-z0-9_-]+\.pdf",
        path,
        re.IGNORECASE,
    ):
        raise ValueError
    stamp = datetime.strptime(row["ADDDATE"], "%Y-%m-%d %H:%M:%S").replace(
        tzinfo=SHANGHAI
    )
    return Notice(
        source=f"sse:{stock_id}",
        id=path,
        stock_id=stock_id,
        title=row["TITLE"],
        published_at=stamp,
        source_date=date.fromisoformat(row["SSEDATE"]),
        url="https://www.sse.com.cn" + path,
    )


def _parse(text: str) -> tuple[list, int]:
    wrapper = re.fullmatch(r"report\((.*)\);?", text.strip(), re.DOTALL)
    if not wrapper:
        raise ValueError
    result = json.loads(wrapper.group(1))
    if not isinstance(result, dict) or result.get("success", True) in (False, "false"):
        raise ValueError
    page = result["pageHelp"]
    data, total = page["data"], page["total"]
    if (
        page["pageNo"] != 1
        or not isinstance(data, list)
        or type(total) is not int
        or total < len(data)
    ):
        raise ValueError
    return data, total


async def fetch_sse(
    stock_id: str, since: datetime, until: datetime, client: httpx.AsyncClient
) -> Batch:
    batch = Batch(source=f"sse:{stock_id}", coverage={stock_id}, status="failure")
    if not stock_id.startswith("SH."):
        batch.errors = ["上交所来源只支持沪市代码"]
        return batch
    # SSE filters by issue date, which can follow a Friday evening upload.
    params = {
        "jsonCallBack": "report",
        "isPagination": "true",
        "pageHelp.pageSize": 25,
        "pageHelp.pageNo": 1,
        "pageHelp.beginPage": 1,
        "pageHelp.endPage": 5,
        "productId": stock_id[3:],
        "securityType": "0101,120100,020100,020200,120200",
        "reportType2": "",
        "reportType": "",
        "beginDate": since.astimezone(SHANGHAI).date().isoformat(),
        "endDate": (until.astimezone(SHANGHAI).date() + timedelta(days=3)).isoformat(),
    }
    try:
        async with asyncio.timeout(30):
            response = await client.get(
                ENDPOINT,
                params=params,
                headers={"Referer": PAGE},
                follow_redirects=False,
            )
            response.raise_for_status()
            rows, total = _parse(response.text)
    except (TimeoutError, httpx.HTTPError, ValueError, KeyError, TypeError):
        batch.errors = ["上交所请求失败或返回格式异常"]
        return batch
    for row in rows:
        try:
            batch.items.append(_notice(row, stock_id))
        except (KeyError, TypeError, ValueError):
            continue
    if total > len(rows):
        batch.errors.append(f"仅获取 {len(rows)}/{total} 条，请缩短窗口或核对原站")
    if len(batch.items) < len(rows):
        batch.errors.append(
            f"有 {len(rows) - len(batch.items)} 条缺少有效代码、时间或原文链接"
        )
    if batch.errors:
        batch.status = "partial_failure" if batch.items else "failure"
    else:
        batch.status = "success" if batch.items else "empty"
    return batch
