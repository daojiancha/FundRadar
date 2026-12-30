import asyncio
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from filelock import FileLock

from .config import load_config
from .documents import download
from .events import select
from .evidence import attach_documents, enrich
from .history import compare
from .holdings import build_index, read_holdings
from .ledger import deliver
from .models import SHANGHAI, Config, ExposureIndex, Holding, JsonlConfig, Report, utc
from .monitor import publish
from .notices import read_jsonl
from .portfolio import refresh
from .report import build_report, save
from .sources import collect

DEMO_TIME = datetime(2026, 10, 20, 8, tzinfo=SHANGHAI)


def demo(path: Path, as_of: datetime = DEMO_TIME, hours: int = 24) -> Report:
    config = load_config(path)
    if (
        config.ai.enabled
        or config.feishu.enabled
        or config.sync_public
        or config.sync_bosera
        or config.sync_chinaamc
        or config.sync_efunds
        or config.ocr
        or config.issuer_pdf
        or config.fetch_pdf
    ):
        raise ValueError("离线演示不接受模型或通知配置")
    if not all(isinstance(s, JsonlConfig) for s in config.sources):
        raise ValueError("离线演示仅支持 JSONL")
    rows = read_holdings(config.holdings) if config.holdings else []
    index = build_index(config, rows, as_of)
    notices = [n for source in config.sources for n in read_jsonl(source.path)]
    return build_report(select(notices, index, as_of, hours), index, as_of, hours)


async def run(
    path: Path,
    as_of: datetime | None,
    hours: int | None,
    out: Path,
    *,
    notify: bool = False,
    model_key: str = "",
    document_dir: Path | None = None,
    prepared: Config | None = None,
    webhook_url: str = "",
) -> tuple[int, Path]:
    config = prepared or load_config(path)
    if notify and not config.feishu.enabled:
        raise ValueError("发送通知需要显式开启 feishu.enabled")
    if hours is None:
        hours = config.lookback_hours
    if not 1 <= hours <= 168:
        raise ValueError("时窗应在 1 至 168 小时之间")
    config.ai._session_key = model_key
    rows = read_holdings(config.holdings) if config.holdings else []
    out.mkdir(parents=True, exist_ok=True)
    with FileLock(out / ".run.lock", timeout=0):
        report, _, code = await collect_snapshot(
            config, rows, as_of, hours, out, document_dir
        )
        if code == 3:
            return 3, save(report, out, diagnostic=True)
        partial = code == 2
        compare(report, out)
        folder = publish(report, out, path) if as_of is None else save(report, out)
        if notify and not await deliver(
            report, path, out, folder, bool(partial), webhook_url=webhook_url
        ):
            partial = True
        return (2 if partial else 0), folder


async def collect_snapshot(
    config: Config,
    rows: list[Holding],
    as_of: datetime | None,
    hours: int,
    out: Path,
    document_dir: Path | None = None,
    *,
    deadline: float | None = None,
) -> tuple[Report, ExposureIndex, int]:
    """Collect under the caller's lock or in a private scratch directory."""
    try:
        async with asyncio.timeout_at(deadline):
            observed, issues = await refresh(config, out, live=as_of is None)
    except TimeoutError:
        if deadline is None:
            raise
        observed, issues = [], ["持仓同步失败，已超时"]
    cutoff = utc(as_of or datetime.now(SHANGHAI))
    index = build_index(config, rows + observed, cutoff)
    index.warnings.extend(issues)
    options = {} if deadline is None else {"deadline": deadline}
    batches = await collect(
        config, index, cutoff - timedelta(hours=hours), cutoff, **options
    )
    items = [item for batch in batches for item in batch.items]
    selection = select(items, index, cutoff, hours)
    if document_dir:
        for event in selection.events:
            url = str(event.url)
            mapped = document_dir / (sha256(url.encode()).hexdigest() + ".txt")
            matches = [
                p
                for p in (
                    mapped,
                    mapped.with_suffix(".pdftext"),
                    mapped.with_suffix(".ocrtext"),
                )
                if p.is_file()
            ]
            if matches:
                config.documents[url] = max(matches, key=lambda p: p.stat().st_mtime_ns)
    attach_documents(selection, config.documents, ocr=config.ocr)
    if config.fetch_pdf:
        try:
            async with asyncio.timeout_at(deadline):
                await download(
                    selection,
                    ocr=config.ocr,
                    issuer_cutoff=cutoff if config.issuer_pdf else None,
                )
        except TimeoutError:
            if deadline is None:
                raise
            issues.append("PDF 超时")
            selection.warnings.append("PDF 超时，保留已取得的证据")
    report = build_report(selection, index, cutoff, hours)
    await enrich(report, selection, config.ai)
    report.mode = "run"
    report.source_status = {b.source: b.status for b in batches}
    covered = set()
    for b in batches:
        covered.update(b.coverage)
        report.warnings.extend(f"{b.source} · {error}" for error in b.errors)
    report.uncovered = sorted(index.targets - covered)
    report.warnings.extend(f"{stock} 未配置对应来源" for stock in report.uncovered)
    if batches and all(b.status == "failure" for b in batches):
        return report, index, 3
    partial = (
        issues
        or report.uncovered
        or report.missing_funds
        or any("failure" in b.status for b in batches)
    )
    return report, index, 2 if partial else 0
