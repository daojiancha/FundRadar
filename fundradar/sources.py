"""Source errors are isolated. Never return raw upstream errors to the report."""

import asyncio
import ssl
from datetime import datetime

import httpx

from . import boc
from .cninfo import fetch_cninfo
from .models import (
    Batch,
    BOCConfig,
    CninfoConfig,
    Config,
    ExposureIndex,
    JsonlConfig,
    RSSConfig,
    SSEConfig,
    SSEWatch,
    SZSEConfig,
    SZSEWatch,
)
from .notices import read_jsonl
from .sse import fetch_sse
from .szse import fetch_szse


async def collect(
    config: Config,
    index: ExposureIndex,
    since: datetime,
    until: datetime,
    *,
    deadline: float | None = None,
) -> list[Batch]:
    if not index.targets:
        return []
    batches = []
    feeds = []
    for source in config.sources:
        if isinstance(source, JsonlConfig):
            name = "jsonl" if not batches else f"jsonl:{len(batches) + 1}"
            try:
                rows = read_jsonl(source.path)
                batches.append(
                    Batch(
                        source=name,
                        coverage=index.targets,
                        items=rows,
                        status="success" if rows else "empty",
                    )
                )
            except (ValueError, OSError):
                batches.append(
                    Batch(
                        source=name,
                        coverage=index.targets,
                        status="failure",
                        errors=["本地公告文件读取或校验失败"],
                    )
                )
        elif isinstance(source, RSSConfig) and source.stock_id in index.targets:
            feeds.append(source)

    if feeds:
        from .bridge.rss import fetch_feed

        slots = asyncio.Semaphore(3)

        async def fetch(spec: RSSConfig) -> Batch:
            async with slots:
                try:
                    async with httpx.AsyncClient(
                        timeout=15,
                        verify=ssl.create_default_context(),
                        follow_redirects=False,
                    ) as client:
                        return await fetch_feed(spec, since, client)
                except (httpx.HTTPError, OSError, ValueError, ExceptionGroup):
                    return Batch(
                        source=f"rss:{spec.stock_id}:{spec.name}",
                        coverage={spec.stock_id},
                        status="failure",
                        errors=["订阅不可用"],
                    )

        batches.extend(await asyncio.gather(*(fetch(spec) for spec in feeds)))
    if any(isinstance(s, CninfoConfig) for s in config.sources):
        for stock in sorted(index.targets):
            batches.append(await fetch_cninfo(stock, since, until))
    for prefix, explicit, watch, fetch_market in [
        ("SH.", SSEConfig, SSEWatch, fetch_sse),
        ("SZ.", SZSEConfig, SZSEWatch, fetch_szse),
    ]:
        stocks = {
            s.stock_id for s in config.sources if isinstance(s, explicit)
        } & index.targets
        if any(isinstance(s, watch) for s in config.sources):
            targets = sorted(
                (t for t in index.targets if t.startswith(prefix)),
                key=lambda t: (t not in index.direct, t),
            )
            stocks.update(targets[:20])
        if not stocks:
            continue
        async with httpx.AsyncClient(
            timeout=15, verify=ssl.create_default_context()
        ) as client:
            for i, stock in enumerate(sorted(stocks)):
                if (
                    deadline is not None
                    and asyncio.get_running_loop().time() >= deadline
                ):
                    break
                try:
                    async with asyncio.timeout_at(deadline):
                        if i:
                            await asyncio.sleep(1)
                        batches.append(await fetch_market(stock, since, until, client))
                except TimeoutError:
                    if deadline is None:
                        raise
                    break
    if boc.STOCK in index.targets and any(
        isinstance(s, BOCConfig) for s in config.sources
    ):
        async with httpx.AsyncClient(
            timeout=15, verify=ssl.create_default_context()
        ) as client:
            batches.append(await boc.fetch_boc(since, until, client))
    return batches
