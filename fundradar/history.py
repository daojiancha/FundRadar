"""Local-only references to earlier announcements. No inferred changes."""

import re
from pathlib import Path

from .evidence import AMOUNT
from .models import Previous, Report


def _topic(row):
    # Require matching title text apart from fiscal year and whitespace.
    name = re.sub(r"\s+", "", row.title)
    return row.stock_id, row.source, re.sub(r"20[0-9]{2}(?=年)", "", name)


def compare(report: Report, root: Path) -> None:
    current = [
        e
        for e in report.events
        if e.pdf_text and e.excerpt and not e.ocr_pages and not e.conflict
    ]
    if not current:
        return
    for e in current:
        e.numbers = list(dict.fromkeys(AMOUNT.findall(e.excerpt)))[:8]
    candidates = {}
    checked = 0
    for folder in sorted((root / "runs").glob("*"), reverse=True):
        # Sorted directory names are generated in Shanghai local time.
        if folder.name[:15] > report.as_of.strftime("%Y%m%dT%H%M%S"):
            continue
        path = folder / "report.json"
        if not path.is_file():
            continue
        if checked >= 60:
            break
        checked += 1
        try:
            if path.stat().st_size > 8_000_000:
                continue
            prior = Report.model_validate_json(path.read_bytes())
        except (ValueError, OSError):
            continue
        if prior.mode != "run" or prior.as_of >= report.as_of:
            continue
        for row in prior.events:
            if row.pdf_text and row.excerpt and not row.ocr_pages and not row.conflict:
                candidates.setdefault(_topic(row), []).append(row)
        if len(candidates) > 1000:
            break
    for e in current:
        matches = (
            r
            for r in candidates.get(_topic(e), [])
            if r.id != e.id and r.published_at < e.published_at
        )
        last = max(matches, key=lambda r: r.published_at, default=None)
        if last:
            e.previous = Previous(
                title=last.title,
                url=last.issuer_pdf_url or last.url,
                published_at=last.published_at,
                excerpt=last.excerpt,
                pages=last.pages,
            )
