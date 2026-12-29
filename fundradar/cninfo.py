"""Validate licensed CNINFO exports. The upstream HTTP transport stays disabled."""

import re
from datetime import datetime
from urllib.parse import parse_qs, urlsplit

from .models import SHANGHAI, Batch, Notice


def _notice(row: dict, stock_id: str) -> Notice:
    code, name, title, time, link = (
        row[key] for key in ("代码", "简称", "公告标题", "公告时间", "公告链接")
    )
    if not all(
        isinstance(x, str) and x.strip() for x in (code, name, title, time, link)
    ):
        raise ValueError
    parts = urlsplit(link)
    host = parts.hostname or ""
    if parts.scheme != "https" or not (
        host == "cninfo.com.cn" or host.endswith(".cninfo.com.cn")
    ):
        raise ValueError
    params = parse_qs(parts.query, keep_blank_values=True)
    ids = params["announcementId"]
    if len(ids) != 1 or not re.fullmatch("[0-9]+", ids[0]):
        raise ValueError
    if not re.fullmatch(r"(?:SH\.6|SZ\.[03])[0-9]{5}", stock_id):
        raise ValueError
    if code != stock_id[3:] or params.get("stockCode", [code]) != [code]:
        raise ValueError
    if not re.match(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}", time):
        raise ValueError
    stamp = datetime.fromisoformat(time)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=SHANGHAI)
    return Notice(
        source=f"cninfo:{stock_id}",
        id=ids[0],
        stock_id=stock_id,
        title=title,
        url=link,
        published_at=stamp,
    )


def normalize_cninfo(rows: list[dict], stock_id: str) -> Batch:
    batch = Batch(source=f"cninfo:{stock_id}", coverage={stock_id}, status="empty")
    for row in rows:
        try:
            batch.items.append(_notice(row, stock_id))
        except (KeyError, TypeError, ValueError):
            continue
    if len(batch.items) != len(rows):
        batch.errors.append(f"巨潮记录校验失败 {len(rows) - len(batch.items)} 条")
        batch.status = "partial_failure" if batch.items else "failure"
    elif batch.items:
        batch.status = "success"
    return batch


async def fetch_cninfo(stock_id: str, since: datetime, until: datetime) -> Batch:
    return Batch(
        source=f"cninfo:{stock_id}",
        coverage={stock_id},
        status="failure",
        errors=["巨潮在线采集未启用，AKShare 路径使用 HTTP，需核实授权和传输安全。"],
    )
