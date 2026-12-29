"""Narrow the Horizon feed client to one configured URL without redirecting."""

import asyncio
import io
from datetime import datetime
from hashlib import sha256

import feedparser
import httpx
from src.models import RSSSourceConfig
from src.scrapers.base import URL_IS_FALLBACK_KEY
from src.scrapers.rss import RSSScraper

from ..models import Batch, Notice, RSSConfig


class _SingleFeed:
    def __init__(self, client: httpx.AsyncClient, url: str):
        self.client = client
        self.url = url
        self.incomplete = False

    async def get(self, url, **kwargs):
        if url != self.url:
            raise ValueError("禁止更改订阅地址")
        kwargs["follow_redirects"] = False
        response = await self.client.get(url, **kwargs)
        if response.is_success:
            # Horizon omits undated entries and may recover truncated XML.
            # Audit the same bytes without issuing a second request.
            feed = feedparser.parse(io.BytesIO(response.content))
            self.incomplete = bool(feed.bozo) or any(
                not any(
                    dict.get(entry, key)
                    for key in ("published_parsed", "updated_parsed", "created_parsed")
                )
                for entry in feed.entries
            )
        return response


async def fetch_feed(
    spec: RSSConfig, since: datetime, client: httpx.AsyncClient
) -> Batch:
    name = f"rss:{spec.stock_id}:{spec.name}"
    batch = Batch(source=name, coverage={spec.stock_id}, status="failure")
    config = RSSSourceConfig(name=spec.name, url=spec.url)
    transport = _SingleFeed(client, str(spec.url))
    scraper = RSSScraper([config], transport, extractors=None)
    try:
        async with asyncio.timeout(30):
            result = await scraper.fetch(since)
        if transport.incomplete:
            batch.errors.append("订阅格式异常或条目缺少有效时间")
        if result.failures:
            batch.errors.append("订阅请求或解析失败")
        for item in result.items:
            if item.metadata.get(URL_IS_FALLBACK_KEY) or item.title == "Untitled":
                batch.errors.append("缺少原文链接或标题")
                continue
            try:
                batch.items.append(
                    Notice(
                        source=name,
                        id=sha256(item.id.encode()).hexdigest(),
                        stock_id=spec.stock_id,
                        title=item.title,
                        url=item.url,
                        published_at=item.published_at,
                        body=item.content,
                    )
                )
            except ValueError:
                batch.errors.append("条目字段无效")
        if not batch.errors:
            batch.status = "success" if batch.items else "empty"
        elif batch.items:
            batch.status = "partial_failure"
        batch.errors = list(dict.fromkeys(batch.errors))
    except TimeoutError:
        batch.errors = ["订阅超时"]
    return batch
