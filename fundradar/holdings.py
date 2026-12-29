import csv
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .models import SHANGHAI, Config, ExposureIndex, Holding, utc


def read_holdings(path: Path) -> list[Holding]:
    groups = defaultdict(dict)
    totals = defaultdict(Decimal)
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        columns = reader.fieldnames or []
        if sorted(columns) != sorted(set(Holding.model_fields) - {"observed"}):
            raise ValueError("持仓行 1：列名缺失、重复或未知")
        try:
            for record in reader:
                row = Holding.model_validate(record)
                key = row.fund_id, row.period_end, row.disclosed_at
                group = groups[key]
                if row.stock_id in group:
                    raise ValueError("同组股票重复")
                if group:
                    first = next(iter(group.values()))
                    if (row.scope, row.report_url) != (first.scope, first.report_url):
                        raise ValueError("同组披露范围或链接不同")
                group[row.stock_id] = row
                totals[key] += row.weight_pct
                if totals[key] > Decimal("100.10") or (
                    row.scope == "top10" and len(group) > 10
                ):
                    raise ValueError("持仓数量或权重超限")
                rows.append(row)
        except (ValueError, csv.Error) as error:
            raise ValueError(f"持仓行 {reader.line_num}：{error}") from error
    return rows


def build_index(config: Config, rows: list[Holding], as_of: datetime) -> ExposureIndex:
    cutoff = utc(as_of)
    today = cutoff.astimezone(SHANGHAI).date()
    snapshots = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row.disclosed_at <= cutoff:
            snapshots[row.fund_id][row.period_end, row.disclosed_at].append(row)

    by_stock = defaultdict(list)
    missing, warnings = [], []
    for fund in sorted(config.watch.funds):
        versions = snapshots[fund]
        if not versions:
            missing.append(fund)
            warnings.append(f"{fund} 缺少截至报告时点可用的披露")
            continue
        latest = max(versions)
        if (today - latest[0]).days > 120:
            warnings.append(f"{fund} 报告期末距今已超过 120 天")
        if any(r.observed for r in versions[latest]):
            warnings.append(
                f"{fund} 期末 {latest[0]}，使用{'博时' if fund in config.sync_bosera else '华夏' if fund in config.sync_chinaamc else '易方达' if fund in config.sync_efunds else '天天基金'}前十大持仓。{latest[1].astimezone(SHANGHAI):%Y-%m-%d %H:%M} 为本机首次观察时间，非官方披露时间"
            )
        # The whole snapshot replaces the previous one, including dropped stocks.
        for row in versions[latest]:
            by_stock[row.stock_id].append(row)
    direct = set(config.watch.stocks)
    return ExposureIndex(
        targets=direct.union(by_stock),
        direct=direct,
        by_stock=by_stock,
        missing_funds=missing,
        warnings=warnings,
    )
