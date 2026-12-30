"""Opt-in, point-in-time observations of managers' public top-ten tables."""

import asyncio
import json
import re
import ssl
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

import httpx
from bs4 import BeautifulSoup
from pydantic import TypeAdapter

from . import bosera
from .lookup import fund_snapshot
from .models import Config, Holding


def product(fund: str, chinaamc: bool = False) -> str:
    if chinaamc:
        return f"https://www.chinaamc.com/fund/{fund[2:]}/zichanzuhe.shtml"
    return f"https://www.efunds.com.cn/fund/{fund[2:]}.shtml"


def parse_efunds(html: str, fund: str, seen: datetime) -> list[Holding]:
    def variable(name):
        values = re.findall(
            r"^[ \t]*var\s+" + name + r"\s*=\s*(.+)$", html, re.MULTILINE
        )
        if len(values) != 1:
            raise ValueError("持仓数据缺失或不唯一")
        return values[0]

    if not re.match(r"""^["']""" + fund[2:] + r"""["']""", variable("fundCode")):
        raise ValueError("基金代码不符")
    period = re.match(
        r"""["'](\d{4}-(?:03-31|06-30|09-30|12-31))["']""",
        variable("assets_searchDate"),
    )
    if not period:
        raise ValueError("期末异常")
    groups, _ = json.JSONDecoder().raw_decode(variable("investList"))
    try:
        (group,) = [
            g
            for g in groups
            if g["type"] == "1" and g["typeName"] == "占基金资产净值前十名股票投资明细"
        ]
        rows = []
        for i, r in enumerate(group["investInfoData"], 1):
            if r["norder"] != str(i):
                raise ValueError("持仓序号异常")
            exchange = {"XSHG": "SH", "XSHE": "SZ"}[r["mktcode"]]
            rows.append(
                Holding(
                    fund_id=fund,
                    period_end=period[1],
                    disclosed_at=seen,
                    observed=True,
                    stock_id=exchange + "." + r["symbol"],
                    report_url=product(fund),
                    scope="top10",
                    weight_pct=r["formatratio"],
                )
            )
        return _checked(rows, group["totalRatio"])
    except (TypeError, KeyError, InvalidOperation) as exc:
        raise ValueError("持仓格式变化") from exc


def _checked(rows, ratio):
    total = sum(r.weight_pct for r in rows)
    if (
        len(rows) != 10
        or len({r.stock_id for r in rows}) != 10
        or total > Decimal("100.10")
        or not Decimal(ratio).is_finite()
        or abs(Decimal(ratio) - total) > Decimal("0.06")
    ):
        raise ValueError("前十大持仓不完整")
    return rows


def parse_chinaamc(html: str, fund: str, seen: datetime) -> list[Holding]:
    doc = BeautifulSoup(html, "html.parser")
    try:
        if (
            doc.select_one("#codetext").get_text(strip=True)
            != f"（基金代码：{fund[2:]}）"
        ):
            raise ValueError("基金代码不符")
        chart = doc.select_one("#p_echart3")
        title = chart.find_previous(class_="tit").get_text("", strip=True)
        period = re.fullmatch(
            r"前十股票截止日期\s*(\d{4}-(?:03-31|06-30|09-30|12-31))", title
        )
        if not period:
            raise ValueError("期末异常")
        table = [
            [item.get_text(strip=True) for item in r.select(".item")]
            for r in chart.find_next_sibling(class_="ul").select(".li")
        ]
        if not table or table[0] != ["股票代码", "股票简称", "占净值比（%）"]:
            raise ValueError("表头异常")
        rows = []
        for code, _, weight in table[1:]:
            if not re.fullmatch(r"(?:6[0-9]|00|30)[0-9]{4}", code):
                raise ValueError("仅支持沪深股票")
            rows.append(
                Holding(
                    fund_id=fund,
                    period_end=period[1],
                    disclosed_at=seen,
                    observed=True,
                    stock_id=("SH." if code.startswith("6") else "SZ.") + code,
                    report_url=product(fund, True),
                    scope="top10",
                    weight_pct=weight,
                )
            )
        (ratio,) = re.findall(
            r"前十股票持仓占净值比：\s*([0-9.]+)%", doc.get_text(strip=True)
        )
        return _checked(rows, ratio)
    except (AttributeError, TypeError, InvalidOperation) as exc:
        raise ValueError("持仓格式变化") from exc


async def _observe(client, fund, chinaamc):
    async with (
        asyncio.timeout(20),
        client.stream("GET", product(fund, chinaamc)) as resp,
    ):
        resp.raise_for_status()
        raw = bytearray()
        async for chunk in resp.aiter_bytes():
            raw.extend(chunk)
            if len(raw) > 3_000_000:
                raise ValueError("页面过大")
    if chinaamc:
        try:
            html = raw.decode("utf-8")
        except UnicodeDecodeError:
            html = raw.decode("gb18030")
        return parse_chinaamc(html, fund, datetime.now(UTC))
    return parse_efunds(raw.decode("utf-8"), fund, datetime.now(UTC))


async def refresh(
    config: Config, out: Path, *, live: bool
) -> tuple[list[Holding], list[str]]:
    # The caller holds the output directory lock. Never assign today's snapshot
    # to an earlier report date, including a later re-run of a historical window.
    rows = []
    warnings = []
    cache = out / "observations"
    funds = (
        config.sync_efunds
        + config.sync_chinaamc
        + config.sync_bosera
        + config.sync_public
    )
    if not funds:
        return rows, warnings
    cache.mkdir(exist_ok=True)
    adapter = TypeAdapter(list[Holding])
    async with httpx.AsyncClient(
        verify=ssl.create_default_context(), timeout=15, follow_redirects=False
    ) as client:
        for i, fund in enumerate(funds):
            chinaamc = fund in config.sync_chinaamc
            is_bosera = fund in config.sync_bosera
            public = fund in config.sync_public
            manager = (
                "天天基金"
                if public
                else "博时"
                if is_bosera
                else "华夏"
                if chinaamc
                else "易方达"
            )
            path = cache / (
                (
                    "public-"
                    if public
                    else "bosera-"
                    if is_bosera
                    else "chinaamc-"
                    if chinaamc
                    else ""
                )
                + fund
                + ".json"
            )
            history = adapter.validate_json(path.read_bytes()) if path.exists() else []
            if live:
                if i:
                    await asyncio.sleep(1)
                try:
                    if public:
                        observed, skipped = await fund_snapshot(fund[2:])
                        if skipped or len(observed) != 10:
                            raise ValueError("仅存储完整沪深前十持仓")
                    elif is_bosera:
                        observed = await bosera.observe(client, fund)
                    else:
                        observed = await _observe(client, fund, chinaamc)
                    if history and observed[0].period_end < history[-1].period_end:
                        raise ValueError("来源期末回退")
                except (TimeoutError, httpx.HTTPError, ValueError, RecursionError):
                    warnings.append(f"{fund} {manager}持仓同步失败，仅使用已有可用快照")
                else:

                    def identity(batch):
                        return [(r.period_end, r.stock_id, r.weight_pct) for r in batch]

                    if identity(history[-10:]) != identity(observed):
                        history.extend(observed)
                        tmp = cache / uuid4().hex
                        tmp.write_bytes(adapter.dump_json(history))
                        tmp.replace(path)
            rows.extend(history)
    return rows, warnings
