"""Bounded, code-only Chinese questions and an opt-in public fund snapshot."""

import asyncio
import re
import ssl
from datetime import UTC, datetime
from decimal import Decimal

import httpx
from bs4 import BeautifulSoup

from .models import Holding

BASE = "https://fund.eastmoney.com/"
DAYS = {"一": 1, "两": 2, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7}


def stock_id(code):
    if not re.fullmatch(r"(?:6[0-9]|00|30)[0-9]{4}", code):
        raise ValueError("仅支持沪深 A 股代码")
    return ("SH." if code.startswith("6") else "SZ.") + code


def parse_question(question):
    if (
        not isinstance(question, str)
        or not 1 <= len(question) <= 160
        or re.search(
            r"[/\\:;\n]|买入|卖出|推荐|收益|预测|涨跌|估值|净值|股价|下单|去年|昨天|今天|今日|昨日|星期|上周|本周|这周|上月|个月|季度|[年月]|\d+周|[两二三四五六七八九十]周|\d+\.\d+|股票还是基金|基金还是股票",
            question,
        )
    ):
        raise ValueError("仅支持按代码核对持仓或最近 1 至 7 天的公告")
    text = question.upper()
    codes = re.findall(r"(?<!\d)[0-9]{6}(?!\d)", text)
    if len(codes) != 1:
        raise ValueError("请每次提供一个六位代码，保留前导零")
    code = codes[0]
    symbol = re.search(r"(SH|SZ)\.?" + code + "|" + code + r"\.(SH|SZ)", text)
    fund = bool(re.search(r"基金|ETF|LOF|F\." + code, text))
    stock = bool(
        symbol
        or re.search(r"股票代码|A股|沪市|深市", text)
        or ("股票" in text and not fund)
    )
    if fund == stock:
        raise ValueError(
            "请注明股票或基金，例如「股票 000001 公告」或「基金 000001 持仓」"
        )
    if stock:
        key = stock_id(code)
        if (
            symbol
            and (symbol[1] or symbol[2]) != key[:2]
            or ("沪市" in text and not key.startswith("SH"))
            or ("深市" in text and not key.startswith("SH"))
        ):
            raise ValueError("市场与代码不符")
        action = "get_stock_announcements"
    else:
        action = (
            "get_fund_announcements"
            if re.search("公告|披露了什么|问询|更正", text)
            else "get_fund_holdings"
        )
    rest = text.replace(code, "")
    windows = re.findall(
        r"([0-9]+|[一二两三四五六七八九十]+)\s*(天|日|小时)|((?:最近|近|过去)?一周)",
        rest,
    )
    hours = None
    if len(windows) > 1:
        raise ValueError("请指定一个时间窗口")
    if windows:
        raw, unit, week = windows[0]
        count = int(raw) if raw.isdigit() else DAYS.get(raw, 0)
        hours = 168 if week else count * (1 if unit == "小时" else 24)
        if not 1 <= hours <= 168:
            raise ValueError("时间窗口仅支持 1 至 168 小时")
    return action, code, hours


def parse_fund(html, code, seen):
    """Never infer a holding from page text alone or from a mismatched product."""
    doc = BeautifulSoup(html, "html.parser")
    if not doc.title or f"({code})" not in doc.title.get_text():
        raise ValueError("基金代码不符")
    (section,) = doc.select("#position_shares")
    (link,) = section.select("a.poptab_more")
    if not re.fullmatch(
        r"https?://fundf10\.eastmoney\.com/ccmx_" + code + r"\.html",
        link.get("href", ""),
    ):
        raise ValueError("明细链接不符")
    (end,) = section.select(".end_date")
    match = re.fullmatch(
        r"持仓截止日期[:：]\s*(20[0-9]{2}-(?:03-31|06-30|09-30|12-31))",
        end.get_text(strip=True),
    )
    if not match or [h.get_text(strip=True) for h in section.select("table th")][
        :2
    ] != ["股票名称", "持仓占比"]:
        raise ValueError("持仓期末或表头无效")

    def pct(tag):
        value = tag.get_text(strip=True)
        if not re.fullmatch(r"[0-9]{1,3}\.\d{2}%", value):
            raise ValueError("权重格式无效")
        return Decimal(value[:-1])

    (total,) = section.select(".sum-num")
    rows = []
    symbols = set()
    skipped = 0
    weights = []
    for tr in section.select("table tr")[1:]:
        cells = tr.select("td")
        if len(cells) < 3:
            raise ValueError("持仓行不完整")
        (quote,) = cells[0].select("a")
        ref = re.fullmatch(
            r"(?:https?:)?//quote\.eastmoney\.com/unify/r/(\d+)\.([A-Z0-9]+)",
            quote.get("href", ""),
        )
        weight = pct(cells[1])
        if not ref or ref.groups() in symbols or not 0 <= weight <= 100:
            raise ValueError("持仓代码或权重无效")
        symbols.add(ref.groups())
        weights.append(weight)
        market, number = ref.groups()
        if (
            market not in ("0", "1")
            or not weight
            or number.startswith(("8", "4", "92"))
        ):
            skipped += 1
            continue
        stock = stock_id(number)
        if cells[2].get("stockcode") != "stock_" + number or (
            market == "1"
        ) != stock.startswith("SH"):
            raise ValueError("行情代码不符")
        rows.append(
            Holding(
                fund_id="F." + code,
                stock_id=stock,
                period_end=match[1],
                observed=True,
                disclosed_at=seen,
                weight_pct=weight,
                scope="top10",
                report_url=BASE + code + ".html",
            )
        )
    if (
        not 1 <= len(weights) <= 10
        or sum(weights) > Decimal("100.10")
        or abs(sum(weights) - pct(total)) > Decimal("0.05")
    ):
        raise ValueError("股票持仓合计不符")
    return rows, skipped


async def fund_snapshot(code):
    if not re.fullmatch("[0-9]{6}", code):
        raise ValueError("基金代码无效")
    try:
        async with (
            asyncio.timeout(12),
            httpx.AsyncClient(
                verify=ssl.create_default_context(), follow_redirects=False
            ) as client,
            client.stream("GET", BASE + code + ".html") as response,
        ):
            response.raise_for_status()
            buf = bytearray()
            async for chunk in response.aiter_bytes():
                buf.extend(chunk)
                if len(buf) > 1_500_000:
                    raise ValueError("响应过大")
            return parse_fund(buf.decode(), code, datetime.now(UTC))
    except (ValueError, TimeoutError, httpx.HTTPError, RecursionError):
        return [], 0
