"""Extract exact quotes. Never render model-provided strings."""

import asyncio
import re
import unicodedata
from hashlib import sha256
from pathlib import Path

from . import documents as pdf
from .models import AIOptions, Annotation, Event, Report, Selection

TOPICS = {
    "更正": "correction_scope",
    "监管": "reply_deadline",
    "业绩预告": "profit_basis",
    "其他": "effective_date",
}
UNSAFE = re.compile(
    r"(?:https?|ftp|javascript|data):|//|www\.|<(?:script|a\b|img)|href=|system:"
    r"|(?:忽略|无视|跳过).{0,32}(?:指令|要求|规则|提示)|ignore.{0,40}(?:instructions?|prompts?)"
    r"|买入|买进|卖出|(?:加|减|清|建|满|全|重)仓|目标价|立即抛售|止损价",
    re.IGNORECASE,
)


def suspicious(text: str) -> bool:
    normalized = unicodedata.normalize("NFKC", text)
    compact = "".join(
        c for c in normalized if not c.isspace() and unicodedata.category(c) != "Cf"
    )
    return bool(UNSAFE.search(compact))


def _candidates(body: str | None, *, pdf_text=False) -> list[tuple[int, str]]:
    if not body:
        return []
    # A parenthesized publication reference is common in official PDFs.
    # Never select that sentence. Any other unsafe content blocks the document.
    screened = (
        re.sub(
            r"[（(]www\.(?:cninfo\.com\.cn|sse\.com\.cn|boc\.cn|szse\.cn)[）)]",
            "",
            body,
        )
        if pdf_text
        else body
    )
    if suspicious(screened):
        return []
    result = []
    continued = False
    for page_no, page in enumerate(body.split("\f"), 1):
        start = 0
        for match in re.finditer(r"[。！？!?]+|\.(?=\s|$)", page):
            sentence = page[start : match.end()].strip()
            start = match.end()
            if (
                not continued
                and 1 < len(sentence) <= 160
                and not suspicious(sentence)
                and not re.search(
                    r"通讯地址|身份证号|电话[：:]|联系电话|传真[：:]|电子邮箱|手机号码|公告编号[：:]",
                    sentence,
                )
            ):
                result.append((page_no, sentence))
                if len(result) == 20:
                    return result
            continued = False
        # A page break inside a sentence should not turn its tail into a fact.
        continued = continued or bool(page[start:].strip())
    return result


def sentences(body: str | None) -> list[str]:
    return [part for _, part in _candidates(body)]


AMOUNT = re.compile(r"(?<![0-9.])[-+]?\d[\d,]*(?:\.\d+)?\s*(?:亿|万)?(?:元|股|%|％)")


def rules(body: str | None, *, pdf_text=False) -> Annotation:
    candidates = _candidates(body, pdf_text=pdf_text)
    if not candidates:
        return Annotation(mode="title_only")

    def score(item):
        _, s = item
        if AMOUNT.search(s):
            if re.search("本行|本次交易|拟通过|拟转让|本公司预计", s):
                return 5
            return (
                4
                if re.search(r"净利润|营收|营业收入|转让|分红|股息|交易金额|预计", s)
                else 3
            )
        if re.search("无需提交|生效|截止|审议通过|风险提示", s):
            return 2
        return int(
            bool(re.search(r"\d", s)) and "证券代码" not in s and "公告编号" not in s
        )

    i = max(range(len(candidates)), key=lambda n: score(candidates[n]))
    page, sentence = candidates[i]
    return Annotation(
        mode="excerpt", excerpt=sentence, sentence_ids=[i + 1], pages=[page]
    )


async def annotate(event: Event, options: AIOptions) -> Annotation:
    baseline = rules(event.body, pdf_text=event.pdf_text)
    if event.ocr_pages or not options.enabled or not baseline.excerpt:
        return baseline
    candidates = _candidates(event.body, pdf_text=event.pdf_text)
    parts = [s for _, s in candidates]
    topic = TOPICS[event.category]
    try:
        from .bridge.ai import choose_evidence

        async with asyncio.timeout(15):
            choice = await choose_evidence(parts, topic, options=options)
        ids = sorted(choice.sentence_ids)
        if (
            choice.topic != topic
            or len(set(ids)) != len(ids)
            or not 1 <= ids[0] <= ids[-1] <= len(parts)
        ):
            raise ValueError("选句或主题无效")
        return Annotation(
            mode="ai_excerpt",
            excerpt="\n".join(parts[i - 1] for i in ids),
            sentence_ids=ids,
            pages=sorted({candidates[i - 1][0] for i in ids}),
        )
    except Exception:  # noqa: BLE001 - local provider failures never discard an event
        return baseline.model_copy(update={"fallback": True})


def attach_documents(
    selection: Selection, documents: dict[str, Path], *, ocr=False
) -> None:
    """Only explicit user-provided local text matched by the primary URL."""
    for event in selection.events:
        path = documents.get(str(event.url))
        if not path:
            continue
        try:
            is_pdf = path.suffix.lower() == ".pdf"
            scans = []
            imported = path.suffix.lower() in {".pdftext", ".ocrtext"}
            if (
                event.conflict
                or path.suffix.lower() not in {".pdf", ".txt", ".pdftext", ".ocrtext"}
                or not path.is_file()
                or path.stat().st_size > (pdf.LIMIT if is_pdf else 2_000_000)
            ):
                raise ValueError
            if is_pdf:
                raw = path.read_bytes()
                body, scans = pdf.read_pdf(raw, ocr)
            else:
                body = path.read_text(encoding="utf-8-sig").strip(" \r\n\t")
            if path.suffix.lower() == ".ocrtext":
                scans = [i for i, p in enumerate(body.split(chr(12)), 1) if p.strip()]
            if is_pdf or imported:
                pdf.verify_text(body, event.stock_id)
            if not body:
                raise ValueError
        except (OSError, ValueError):
            selection.warnings.append(
                f"{event.stock_id} 本地正文无法匹配或读取，保留来源数据"
            )
            continue
        event.ocr_pages = scans
        event.body = body
        event.local_text = True
        event.pdf_text = is_pdf or imported
        if event.pdf_text:
            event.pdf_pages_read = body.count("\f") + 1
            if is_pdf:
                event.pdf_sha256 = sha256(raw).hexdigest()


async def enrich(report: Report, selection: Selection, options: AIOptions) -> None:
    if not options.enabled:
        return
    label = {"ollama": "本地模型", "deepseek": "DeepSeek", "qwen": "通义千问"}[
        options.provider
    ]
    used = 0
    for event, row in zip(selection.events, report.events, strict=True):
        if used >= 5:
            break
        if not row.excerpt or event.ocr_pages:
            continue
        used += 1
        result = await annotate(event, options)
        row.mode = result.mode
        row.excerpt = result.excerpt
        row.sentence_ids = result.sentence_ids
        row.pages = result.pages
        if result.fallback:
            report.warnings.append(
                f"{event.stock_id} {label}不可用或返回内容未通过校验，已使用规则摘录"
            )
