import json
from datetime import datetime
from pathlib import Path

import pytest

from fundradar.config import load_config
from fundradar.holdings import build_index, read_holdings
from fundradar.models import Watch

DEMO = Path(__file__).resolve().parents[1] / "examples/demo"
NOW = datetime.fromisoformat("2026-10-20T08:00:00+08:00")


def test_asof_snapshot():
    cfg = load_config(DEMO / "config.json")
    assert cfg.holdings == DEMO / "holdings.csv"
    rows = read_holdings(cfg.holdings)
    old = build_index(cfg, rows, NOW)
    assert old.targets == {"SH.600001", "SZ.000002"}
    assert len(old.by_stock["SZ.000002"]) == 2
    later = build_index(cfg, rows, datetime.fromisoformat("2026-10-25T01:00:00Z"))
    assert [r.fund_id for r in later.by_stock["SZ.000002"]] == ["F.000022"]
    assert "SH.600001" not in later.by_stock
    assert later.by_stock["SH.600003"][0].fund_id == "F.000011"
    assert later.direct == {"SH.600001"}


@pytest.mark.parametrize(
    "watch",
    [
        {},
        {"stocks": [600001]},
        {"stocks": ["SH.１２３４５６"]},
        {"funds": ["SH.000001"]},
        {"stocks": ["SH.000001"], "typo": []},
    ],
)
def test_identity_and_validation(watch):
    with pytest.raises(ValueError):
        Watch(**watch)


def test_single_asset_kinds(tmp_path):
    data = {
        "watch": {"stocks": ["SZ.000001"] * 2},
        "sources": [{"kind": "jsonl", "path": "a"}],
    }
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data))
    cfg = load_config(path)
    assert cfg.watch.stocks == ["SZ.000001"]
    assert build_index(cfg, [], NOW).targets == {"SZ.000001"}
    cfg.watch = Watch(funds=["F.000011"])
    assert build_index(cfg, [], NOW).missing_funds == ["F.000011"]
    rows = read_holdings(DEMO / "holdings.csv")
    old = build_index(
        cfg, rows[:2], datetime.fromisoformat("2026-10-29T00:00:00+08:00")
    )
    assert old.warnings and not old.direct
    with pytest.raises(ValueError):
        build_index(cfg, rows, NOW.replace(tzinfo=None))


@pytest.mark.parametrize(
    "before,after",
    [
        ("4.00", "-2"),
        ("4.00", "NaN"),
        ("4.00", "93.00"),
        ("SH.600001", "SZ.000002"),
        ("+08:00", ""),
        ("/q2", "/q1"),
        ("top10", "full"),
        ("https://", "https://user@"),
        ("2026-06-30", "2026-08-31"),
        ("4.00", "0"),
        ("4.00", "inf"),
    ],
)
def test_invalid_row_fails_entire_import(tmp_path, before, after):
    lines = (DEMO / "holdings.csv").read_text().splitlines()
    path = tmp_path / "file.csv"
    path.write_text("\n".join([*lines[:2], lines[2].replace(before, after)]))
    with pytest.raises(ValueError, match="行 3"):
        read_holdings(path)


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("period_end", "1782777600"),
        ("period_end", "2026-06-30T00:00:00"),
        ("disclosed_at", "1784109600"),
    ],
)
def test_strict_disclosure_dates(tmp_path, field, bad):
    header, row, *_ = (DEMO / "holdings.csv").read_text().splitlines()
    values = row.split(",")
    values[header.split(",").index(field)] = bad
    path = tmp_path / "bad.csv"
    path.write_text(header + "\n" + ",".join(values))
    with pytest.raises(ValueError, match="行 2"):
        read_holdings(path)
