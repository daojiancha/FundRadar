"""Build a bounded, auditable snapshot before writing either output format."""

import html
import re
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from uuid import uuid4

from filelock import FileLock
from pydantic import HttpUrl

from .evidence import rules
from .models import SHANGHAI, Event, ExposureIndex, Report, ReportEvent, Selection, utc

REVIEWS = {
    "更正": "对照原文，核对修订范围、原因和适用期间。",
    "监管": "核对涉及事项、回复期限和后续回复。收到问询本身不代表违规成立。",
    "业绩预告": "核对利润口径、适用期间和正式财报。",
    "其他": "核对生效日期和相关附件。",
}


def _annotate(event: Event, corrections: dict[str, datetime]) -> ReportEvent:
    annotation = rules(event.body, pdf_text=event.pdf_text)
    related = event.category == "业绩预告" and event.published_at < corrections.get(
        event.stock_id, event.published_at
    )
    return ReportEvent(
        **event.model_dump(exclude={"body"}),
        **annotation.model_dump(exclude={"fallback"}),
        review=REVIEWS[event.category],
        related_correction=related,
    )


def build_report(
    selection: Selection, index: ExposureIndex, as_of: datetime, hours: int
) -> Report:
    corrections = {}
    for event in selection.events:
        if event.category == "更正" and "业绩预告" in event.title:
            corrections[event.stock_id] = max(
                event.published_at, corrections.get(event.stock_id, event.published_at)
            )
    return Report(
        as_of=utc(as_of).astimezone(SHANGHAI),
        hours=hours,
        missing_funds=index.missing_funds,
        funds_configured=bool(index.by_stock or index.missing_funds),
        source_status={"jsonl": "success" if selection.counts["input"] else "empty"},
        counts=selection.counts,
        events=[_annotate(e, corrections) for e in selection.events],
        overlap_evidence=[
            h
            for _, rows in sorted(index.by_stock.items())
            if len(rows) > 1
            for h in rows
        ],
        overlap={
            stock: {r.fund_id: r.weight_pct for r in rows}
            for stock, rows in sorted(index.by_stock.items())
            if len(rows) > 1
        },
        warnings=index.warnings + selection.warnings,
    )


def _text(value: str) -> str:
    single = html.escape(" ".join(value.split()), quote=False)
    return re.sub(r"([\\`*_{}\[\]()#!|~])", r"\\\1", single)


def _link(label: str, url: HttpUrl) -> str:
    safe = quote(str(url), safe=":/?&=%+@,;#-._~")
    return f"[{_text(label)}]({safe})"


def render(report: Report) -> str:
    stocks = {event.stock_id for event in report.events}
    lines = [
        f"# 我的公告早报 · {report.as_of:%Y-%m-%d %H:%M}（北京时间）",
        "",
        "**离线演示** · 仅覆盖导入的数据。内置样例为虚构数据。"
        if report.mode == "demo"
        else "**采集日报** · 仅覆盖已接入来源。",
        "",
        (
            f"过去 {report.hours} 小时，{len(report.events)} 条关联公告涉及 {len(stocks)} 只股票。"
            + (
                f"可用披露中有 {len(report.overlap)} 只股票被多只基金共同列出。"
                if report.funds_configured
                else "未配置基金，仅检查自选股。"
            )
        ),
        "",
    ]
    incomplete = (
        report.missing_funds
        or report.uncovered
        or any(
            s in ("failure", "partial_failure") for s in report.source_status.values()
        )
    )
    if report.mode == "run":
        labels = {
            "success": "正常",
            "empty": "窗口内无条目",
            "failure": "失败",
            "partial_failure": "部分失败",
        }
        lines.extend(["## 来源状态", ""])
        for name, status in report.source_status.items():
            lines.append(f"- {_text(name)} · {labels[status]}")
        if incomplete:
            lines.append("- 覆盖不完整，请核对缺失来源。")
        if any(key.startswith("sse:") for key in report.source_status):
            lines.append(
                "- 沪市按上交所记录时间 ADDDATE 筛选，公告日期 SSEDATE 另列。记录时间不等于法定披露时间。正文以各条的摘录标记为准。"
            )
        if any(key.startswith("boc:") for key in report.source_status):
            lines.append(
                "- 中国银行官网只列公告日，按北京时间次日零点纳入，不代表真实发布时间。"
            )
        if any(key.startswith("szse:") for key in report.source_status):
            lines.append(
                "- 深市按深交所 publishTime 筛选，00:00 可能仅代表公告日期，不能据此推断实际发布时间。"
            )
        if any(key.startswith("rss:") for key in report.source_status):
            lines.append("- RSS 使用源发布时间或更新时间，缺时间的条目可能被跳过。")
        lines.append("")
    for message in report.warnings:
        lines.extend([f"> 注意 · {_text(message)}", ""])
    if report.new_events is not None:
        lines += [
            f"本机首次记录 {len(report.new_events)} 条。首次监控会包含窗口内全部命中。",
            "",
        ]
    if not report.events and not incomplete:
        lines += ["已接入来源中未发现相关公告。", ""]
    previous_section = None
    for i, e in enumerate(report.events, 1):
        section = "优先核对" if e.category in {"监管", "更正"} else "其他关联公告"
        if section != previous_section:
            lines.extend(["## " + section, ""])
            previous_section = section
        label = (
            ("PDF 已解析，无可用摘录" if e.pdf_text else "仅标题")
            if not e.excerpt
            else "正文摘录"
        )
        if e.local_text and e.excerpt:
            label = "本地正文摘录"
        elif e.pdf_text and e.excerpt:
            label = "PDF 摘录（前 5 页内）"
        elif e.source.startswith("rss:") and e.excerpt:
            label = "源摘要"
        if report.new_events and e.event_key in report.new_events:
            label = "新增 · " + label
        lines.extend(
            [
                f"### {i}. {_link(e.title, e.url)}",
                "",
                f"{e.stock_id} · {e.published_at.astimezone(SHANGHAI):%m-%d %H:%M} · {label}",
                "",
            ]
        )
        if report.mode == "run":
            lines.append(f"- 来源 · {_text(e.source)}")
        if e.source_date and e.source.startswith("sse:"):
            lines.append(f"- 公告日期 · {e.source_date}（列表时间为上交所记录时间）")
        if e.source_date and e.source.startswith("boc:"):
            lines.append(f"- 官网公告日期 · {e.source_date}（列表时间为次日纳入时点）")
        if e.direct:
            lines.append("- 直接关注 · 在你的自选股列表中")
        for h in e.holdings:
            scope = "前十大" if h.scope == "top10" else "全部"
            lines.append(
                f"- 历史披露 · {_link(h.fund_id, h.report_url)}（{scope}）"
                f"占该基金净资产 {h.weight_pct}%　期末 {h.period_end}，{'首次观察日' if h.observed else '披露日'} {h.disclosed_at.astimezone(SHANGHAI).date()}"
            )
        for origin in e.origins[1:]:
            date_note = ""
            if origin.source.startswith("sse:") and origin.source_date:
                date_note = f" · 公告日期 {origin.source_date} · 上交所记录时间 {origin.published_at.astimezone(SHANGHAI):%Y-%m-%d %H:%M}"
            lines.append(f"- 另见 {_link(origin.source, origin.url)}{date_note}")
        if e.conflict:
            lines.append("- **版本冲突，需核对原文。**")
        if e.ocr_pages:
            lines.append(
                "- **本机 OCR 识别，第 "
                + "、".join(map(str, e.ocr_pages))
                + " 页。文字和数字可能有误，请核对原图。**"
            )
        if e.issuer_pdf_url:
            lines.append(
                "- 正文来源 · "
                + _link("发行人官网 PDF", e.issuer_pdf_url)
                + "（按入库日和标题匹配，另核对首页证券代码与标题）"
            )
        if e.excerpt:
            if e.pdf_text and e.pages:
                lines.append(
                    f"- PDF 原文 · 第 {', '.join(map(str, e.pages))} 页（读取 {e.pdf_pages_read} 页）"
                )
            method = (
                "OCR 待核对"
                if e.ocr_pages
                else "AI 辅助选句"
                if e.mode == "ai_excerpt"
                else "规则摘录"
            )
            lines.append(
                f"- {method}（候选句 {', '.join(map(str, e.sentence_ids))}） · “{_text(e.excerpt)}”"
            )
        if e.numbers:
            lines.append(
                "- 原句数值 · "
                + "、".join(_text(n) for n in e.numbers)
                + "（须核对主体、期间和单位）"
            )
        if e.previous:
            old = e.previous
            pages = (
                "，第 " + ", ".join(map(str, old.pages)) + " 页" if old.pages else ""
            )
            lines.append(
                f"- 往期对照 · {_link(old.title, old.url)}（{old.published_at.astimezone(SHANGHAI):%Y-%m-%d}{pages}）“{_text(old.excerpt)}”"
            )
        if e.related_correction:
            lines.append("- **同公司有后发预告更正，请并列核对原文。**")
        lines.extend([f"- 核对建议 · {e.review}", ""])
    if report.overlap:
        lines.extend(
            [
                "## 历史持仓重合",
                "",
                "| 股票 | 基金披露 | 范围 | 报告期末 | 披露或观察日 | 占该基金净资产 |",
                "|---|---|---|---|---|---:|",
            ]
        )
        for h in report.overlap_evidence:
            scope = "前十大" if h.scope == "top10" else "全部"
            lines.append(
                f"| {h.stock_id} | {_link(h.fund_id, h.report_url)} | {scope} | {h.period_end} | "
                f"{h.disclosed_at.astimezone(SHANGHAI).date()} | {h.weight_pct}% |"
            )
        lines.append("")
    if report.funds_configured:
        lines.append(
            "历史披露可能滞后，未列出不代表未持有。不同基金的百分比不能直接相加。"
        )
    lines.append("本报仅供信息核对。")
    return "\n".join(lines) + "\n"


def save(report: Report, root: Path, *, diagnostic: bool = False) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    with FileLock(root / ".write.lock", timeout=10):
        runs = root / "runs"
        runs.mkdir(exist_ok=True)
        target = runs / f"{report.as_of:%Y%m%dT%H%M%S}-{uuid4().hex}"
        with TemporaryDirectory(dir=root) as tmp:
            stage = Path(tmp)
            if diagnostic:
                (stage / "diagnostics.json").write_text(
                    report.model_dump_json(
                        include={
                            "as_of",
                            "hours",
                            "source_status",
                            "warnings",
                            "uncovered",
                            "missing_funds",
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                stage.rename(target)
                return target
            (stage / "report.json").write_text(
                report.model_dump_json(indent=2) + "\n", encoding="utf-8"
            )
            (stage / "report.md").write_text(render(report), encoding="utf-8")
            stage.rename(target)
    return target
