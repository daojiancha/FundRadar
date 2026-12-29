"""Bounded text extraction from user PDFs or the exchange's original URL."""

import asyncio
import os
import re
import shutil
import ssl
import subprocess
import sys
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryFile

import httpx

from . import boc, issuer, szse
from .models import Selection

LIMIT = 8_000_000


class NoText(ValueError):
    """No embedded text in any of the inspected pages."""


def ocr_ready():
    asset = Path(sys.prefix) / "share" / "fundradar-ocr" / "chi_sim.traineddata"
    return find_spec("tesserocr") is not None and asset.is_file()


def read_pdf(raw, ocr):
    try:
        return extract(raw), []
    except NoText:
        if not ocr:
            raise
    if not ocr_ready():
        raise ValueError("未安装本地 OCR 组件或语言包")
    text = extract(raw, scan=True)
    return text, [i for i, page in enumerate(text.split(chr(12)), 1) if page.strip()]


def extract(pdf: bytes, *, scan=False) -> str:
    if not pdf.startswith(b"%PDF-") or len(pdf) > LIMIT:
        raise ValueError("无效或过大的 PDF")
    cmd = [sys.executable, "-I", str(Path(__file__).with_name("pdf_worker.py"))]
    if scan:
        cmd.append("--ocr")
    if sys.platform == "linux" and shutil.which("prlimit"):
        cmd = [
            "prlimit",
            "--cpu=22" if scan else "--cpu=6",
            "--as=536870912",
            "--fsize=2000000",
            "--",
            *cmd,
        ]
    try:
        with TemporaryFile() as output:
            subprocess.run(
                cmd,
                input=pdf,
                stdout=output,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=25 if scan else 10,
                env={"OMP_THREAD_LIMIT": "1"}
                | {
                    k: os.environ[k]
                    for k in ("PATH", "SystemRoot", "TEMP", "TMP", "WINDIR")
                    if k in os.environ
                },
            )
            output.seek(0)
            txt = output.read(2_000_001)
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("PDFium 解析失败或超时") from error
    if len(txt) > 2_000_000:
        raise ValueError("文字过多")
    if not txt.strip():
        raise NoText("OCR 未识别到可靠文字" if scan else "没有可用文字")
    return txt.decode("utf-8").strip(" \r\n\t")


async def _pdf(client, url):
    async with asyncio.timeout(20):
        for _ in range(2):
            async with client.stream("GET", url) as response:
                if response.is_redirect and url.host == "www.sse.com.cn":
                    static = url.copy_with(host="static.sse.com.cn")
                    if response.headers.get("location") != str(static):
                        raise ValueError("不接受跨站或路径变更")
                    url = static
                    continue
                response.raise_for_status()
                raw = bytearray()
                async for block in response.aiter_bytes():
                    raw.extend(block)
                    if len(raw) > LIMIT:
                        raise ValueError("文件过大")
                if not raw.startswith(b"%PDF-"):
                    raise ValueError("站点未返回 PDF")
                return bytes(raw)
    raise ValueError("重定向异常")


def _allowed(e):
    url = str(e.url)
    if e.source == "sse:" + e.stock_id:
        return url == "https://www.sse.com.cn" + e.id and re.fullmatch(
            r"/disclosure/listedinfo/announcement/c/(?:new/)?[0-9-]+/[A-Za-z0-9_-]+\.pdf",
            e.id,
            re.IGNORECASE,
        )
    if e.source == "szse:" + e.stock_id:
        return url.startswith(szse.DOWNLOAD) and szse.PATH.fullmatch(
            url[len(szse.DOWNLOAD) :]
        )
    return e.source == boc.SOURCE and e.stock_id == boc.STOCK and boc.PDF.fullmatch(url)


def verify_text(text, stock):
    codes = re.findall(
        r"(?:证券|股票|A股)代码[：:]?([0-9]{6})(?![0-9])",
        re.sub(r"\s+", "", text[:2000]),
    )
    if codes and stock[3:] not in codes:
        raise ValueError("正文证券代码与目标不符")


async def download(selection: Selection, *, issuer_cutoff=None, ocr=False) -> None:
    candidates = [
        e for e in selection.events if not e.body and not e.conflict and _allowed(e)
    ]
    if not candidates:
        return
    # A blocked exchange must not suppress the other exchange's documents.
    blocked = set()
    attempted = 0
    succeeded = 0
    async with httpx.AsyncClient(
        verify=ssl.create_default_context(), follow_redirects=False, timeout=12
    ) as client:
        matches = await issuer.matches(
            client, candidates, issuer_cutoff, selection.warnings
        )
        for e in candidates:
            mirror = matches.get(e.event_key)
            url = httpx.URL(mirror or str(e.url))
            if url.host in blocked or attempted >= 5:
                continue
            if attempted:
                await asyncio.sleep(1)
            attempted += 1
            try:
                raw = await _pdf(client, url)
            except (httpx.HTTPError, ValueError, TimeoutError):
                blocked.add(url.host)
                selection.warnings.append(
                    f"{e.stock_id} 附件请求失败或非 PDF，暂停该站下载"
                )
                continue
            try:
                text, scans = await asyncio.to_thread(read_pdf, raw, ocr)
                verify_text(text, e.stock_id)
                if mirror:
                    issuer.verify(e, text)
                    e.issuer_pdf_url = type(e.url)(mirror)
            except ValueError as exc:
                selection.warnings.append(
                    f"{e.stock_id} PDF 无法核对（{exc}），保留标题"
                )
                continue
            e.ocr_pages = scans
            e.body = text
            e.pdf_text = True
            e.pdf_sha256 = sha256(raw).hexdigest()
            e.pdf_pages_read = text.count("\f") + 1
            succeeded += 1
    if succeeded < len(candidates):
        selection.warnings.append(
            f"已提取 {succeeded}/{len(candidates)} 份 PDF。单次最多尝试 5 份，可补充授权文件。"
        )
