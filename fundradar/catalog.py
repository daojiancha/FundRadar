"""Fetch only public catalogues. Match questions locally, never put them in URLs."""

import asyncio
import json
import re
import ssl
import unicodedata
from io import BytesIO
from time import monotonic
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

import httpx

from .lookup import parse_question

URLS = {
    "sse": "https://www.sse.com.cn/js/common/ssesuggestdata.js",
    "szse": "https://www.szse.cn/api/report/ShowReport?SHOWTYPE=xlsx&CATALOGID=1110&TABKEY=tab1",
    "eastmoney": "https://fund.eastmoney.com/js/fundcode_search.js",
}
DEMO = {
    "sse": [("600001", "甲公司")],
    "szse": [("000002", "乙公司")],
    "eastmoney": [("000011", "演示基金甲"), ("000022", "演示基金乙")],
}


def parse_funds(raw):
    prefix, sep, data = raw.decode("utf-8-sig").partition("=")
    if not sep or prefix.strip() != "var r":
        raise ValueError("未知基金目录")
    records = json.loads(data.strip().removesuffix(";"))
    if not isinstance(records, list):
        raise TypeError("基金表无效")
    return [
        (r[0], r[2])
        for r in records
        if isinstance(r, list)
        and len(r) >= 3
        and isinstance(r[0], str)
        and re.fullmatch("[0-9]{6}", r[0])
        and isinstance(r[2], str)
    ]


def parse_sh(raw):
    return re.findall(
        r'_t\.push\(\{val:"(6[0-9]{5})",val2:"([^"\r\n]{1,32})",',
        raw.decode("utf-8-sig"),
    )


def parse_sz(raw):
    with ZipFile(BytesIO(raw)) as z:
        info = z.getinfo("xl/worksheets/sheet1.xml")
        if info.file_size > 9_000_000:
            raise ValueError("证券目录过大")
        xml = z.read(info).decode("utf-8-sig")
    if "<!" in xml or "\x00" in xml:
        raise ValueError("异常工作表")
    result = []
    for num, row in enumerate(ElementTree.fromstring(xml).iterfind(".//{*}row"), 1):
        pair = {
            cell.get("r"): "".join(cell.itertext()).strip()
            for cell in row.findall("{*}c")
        }
        code, name = pair.get("E" + str(num), ""), pair.get("F" + str(num), "")
        if num == 1 and (code, name) != ("A股代码", "A股简称"):
            raise ValueError("工作表表头变化")
        if name and re.fullmatch("(?:00|30)[0-9]{4}", code):
            result.append((code, name))
    return result


async def _once(source):
    async with (
        httpx.AsyncClient(
            verify=ssl.create_default_context(), follow_redirects=False, timeout=20
        ) as client,
        client.stream("GET", URLS[source]) as response,
    ):
        response.raise_for_status()
        data = bytearray()
        async for chunk in response.aiter_bytes():
            data.extend(chunk)
            if len(data) > 6_000_000:
                raise ValueError("目录过大")
    parser = {"sse": parse_sh, "szse": parse_sz, "eastmoney": parse_funds}[source]
    rows = await asyncio.to_thread(parser, bytes(data))
    return rows if len(rows) >= 500 else None


async def download(source):
    try:
        async with asyncio.timeout(40):
            try:
                return await _once(source)
            except httpx.HTTPStatusError as exc:
                if (
                    exc.response.status_code not in (502, 503, 504)
                    or "Retry-After" in exc.response.headers
                ):
                    raise
            except httpx.TransportError:
                pass
            await asyncio.sleep(1)
            return await _once(source)
    except (
        httpx.HTTPError,
        TimeoutError,
        TypeError,
        ValueError,
        BadZipFile,
        KeyError,
        ElementTree.ParseError,
        RecursionError,
        RuntimeError,
    ):
        return None


def normalize(text):
    return re.sub(r"[\s·()（）-]", "", unicodedata.normalize("NFKC", text)).upper()


def extract(question):
    """Separate a short security name from a supported single-instrument intent."""
    if (
        not isinstance(question, str)
        or not 1 <= len(question) <= 160
        or re.search(
            r"[/\\;:\n]|买入|推荐|卖出|净值|股价|收益|预测|涨跌|估值|下单|还是",
            question,
        )
    ):
        raise ValueError("请提供证券名称和查询目的")
    value = re.sub(
        r"^(?:麻烦|请|帮我|看看|查一下|查询|查查|查|一下|看一下|我想|了解|\s)+",
        "",
        question,
    )
    category = (
        "stock"
        if value.startswith(("股票", "A股"))
        else "fund"
        if value.startswith("基金") or re.search("持仓|重仓", value)
        else "all"
    )
    value = re.sub(r"^(股票|基金|A股)\s*", "", value)
    match = re.fullmatch(
        r"(.+?)(?:的|\s)*(?:(?:最近|近|过去)?(?:一周|[一二三四五六七八九十两0-9]+\s*(?:天|日|小时))|最近|持仓|公告|前十|重仓|关联|有哪些|有什么|发了|披露|发布|[?？]).*",
        value,
    )
    keyword = (match[1] if match else value).strip()
    return keyword, category


def substitute(question, match):
    keyword, _ = extract(question)
    code = match["code"]
    marker = "股票" if match["kind"] == "stock" else "基金"
    rewritten = question.replace(keyword, marker + code, 1)
    return parse_question(rewritten)


class Catalog:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.cache = {}

    async def search(self, keyword, kind, mode, limit=10):
        if (
            not isinstance(keyword, str)
            or not 2 <= len(keyword.strip()) <= 64
            or not re.fullmatch(r"[\u3400-\u9fffA-Za-z0-9 *（）()·\-]+", keyword)
            or kind not in ("stock", "fund", "all")
            or type(limit) is not int
            or not 1 <= limit <= 20
        ):
            raise ValueError("请输入 2 至 64 字的证券名称或六位代码")
        target = normalize(keyword)
        if len(target) < 2:
            raise ValueError("名称过短")
        if mode not in ("demo", "on_demand"):
            raise ValueError("此模式不访问证券目录，请按代码查询")
        selected = [
            s for s in URLS if kind == "all" or (s == "eastmoney") == (kind == "fund")
        ]
        if mode == "demo":
            tables = DEMO
        else:
            async with self.lock:
                stale = [
                    s
                    for s in selected
                    if self.cache.get(s, (0, None))[0] <= monotonic()
                ]
                for source, rows in zip(
                    stale,
                    await asyncio.gather(*(download(s) for s in stale)),
                    strict=True,
                ):
                    self.cache[source] = (monotonic() + (3600 if rows else 30), rows)
                tables = {s: self.cache[s][1] for s in selected}
        found = {}
        statuses = {}
        for source in selected:
            rows = tables[source]
            statuses[source] = "failure" if rows is None else "success"
            for code, name in rows or []:
                label = normalize(name)
                if not name or len(name) > 90 or target not in label and target != code:
                    continue
                asset = "fund" if source == "eastmoney" else "stock"
                found[asset, code] = {
                    "code": code,
                    "name": name,
                    "kind": asset,
                    "source": source,
                    "exact": target in (label, code),
                }
        matches = sorted(
            found.values(),
            key=lambda item: (not item["exact"], len(item["name"]), item["code"]),
        )
        partial = "failure" in statuses.values()
        exact = sum(r["exact"] for r in matches)
        return {
            "mode": mode,
            "fictional": mode == "demo",
            "partial": partial,
            "source_status": statuses,
            "status": "source_unavailable"
            if partial
            else "matched"
            if exact == 1
            else "needs_selection"
            if matches
            else "not_found",
            "items": matches[:limit],
            "total": len(matches),
            "truncated": len(matches) > limit,
        }
