"""Window first, preserve issuer revisions, then associate with disclosed holdings."""

import json
from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
from urllib.parse import unquote_plus, urlsplit

from .models import Event, ExposureIndex, Notice, Origin, Selection, utc


def document_url(item: Notice) -> str:
    url = urlsplit(str(item.url))
    query = "&".join(
        part
        for part in url.query.split("&")
        if not unquote_plus(part.partition("=")[0]).lower().startswith("utm_")
    )
    return url._replace(query=query, fragment="").geturl()


def member_key(item: Notice) -> str:
    fields = [item.source, item.stock_id, item.id, item.title, item.body or ""]
    return sha256(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()


def classify(title: str) -> str:
    if "更正" in title or "修正" in title:
        return "更正"
    if "问询" in title or "监管" in title.replace("监管协议", ""):
        return "监管"
    if "业绩预告" in title:
        return "业绩预告"
    return "其他"


def priority(event: Event):
    tier = {"更正": 0, "监管": 0, "业绩预告": 1, "其他": 2}
    return (
        tier[event.category],
        not event.direct,
        -len(event.holdings),
        -event.published_at.timestamp(),
        event.event_key,
    )


def _groups(items: list[Notice]):
    versions = defaultdict(set)
    unique = {}
    for item in sorted(
        items, key=lambda n: (n.source, n.id, n.published_at, str(n.url), n.body or "")
    ):
        key = member_key(item)
        versions[item.source, item.stock_id, item.id].add(key)
        unique.setdefault(key, item)

    # A source with multiple versions must never have one of its revisions
    # paired with a mirror of a different revision. Group identical text first.
    docs = defaultdict(list)
    for item in unique.values():
        docs[item.stock_id, document_url(item), item.title].append(item)

    for records in docs.values():
        ambiguous = len({n.source for n in records}) < len(records) or any(
            len(versions[n.source, n.stock_id, n.id]) > 1 for n in records
        )
        groups = defaultdict(list)
        for item in records:
            matches = groups[item.body if ambiguous else None]
            target = next(
                (group for group in matches if item.source not in group), None
            )
            if target is None:
                target = {}
                matches.append(target)
            target[item.source] = item
        for group in (g for matches in groups.values() for g in matches):
            members = list(group.values())
            conflict = any(
                len(versions[n.source, n.stock_id, n.id]) > 1 for n in members
            )
            yield members, conflict


def select(
    items: list[Notice], index: ExposureIndex, as_of: datetime, hours: int
) -> Selection:
    if not 1 <= hours <= 168:
        raise ValueError("时窗应在 1 至 168 小时之间")
    end = utc(as_of)
    start = end - timedelta(hours=hours)
    inside = [item for item in items if start <= item.published_at < end]
    counts = {
        "input": len(items),
        "outside_window": len(items) - len(inside),
        "duplicate": len(inside),
        "unmatched": 0,
    }
    events = []
    warnings = []
    for members, conflict in _groups(inside):
        counts["duplicate"] -= 1
        first = members[0]
        stock = first.stock_id
        if stock not in index.targets:
            counts["unmatched"] += 1
            continue
        if conflict:
            warnings.append(f"{stock} 同一公告标识存在多个版本，请对照原文")
        events.append(
            Event(
                **first.model_dump(),
                event_key=member_key(first),
                member_keys=[member_key(n) for n in members],
                origins=[
                    Origin(**n.model_dump(include=set(Origin.model_fields)))
                    for n in members
                ],
                conflict=conflict,
                direct=stock in index.direct,
                holdings=index.by_stock.get(stock, []),
                category=classify(first.title),
            )
        )
    return Selection(
        events=sorted(events, key=priority),
        counts=counts,
        warnings=sorted(set(warnings)),
    )
