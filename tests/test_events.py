from datetime import datetime, timedelta
from pathlib import Path

import pytest

from fundradar.config import load_config
from fundradar.events import select
from fundradar.holdings import build_index, read_holdings
from fundradar.notices import read_jsonl

DEMO = Path(__file__).resolve().parents[1] / "examples/demo"
NOW = datetime.fromisoformat("2026-10-20T08:00:00+08:00")
INDEX = build_index(
    load_config(DEMO / "config.json"), read_holdings(DEMO / "holdings.csv"), NOW
)
ITEMS = read_jsonl(DEMO / "notices.jsonl")


def test_demo_selection():
    result = select(ITEMS, INDEX, NOW, 24)
    assert [e.id for e in result.events] == ["a2", "b1", "a1"]
    assert result.counts == {
        "input": 7,
        "outside_window": 2,
        "duplicate": 1,
        "unmatched": 1,
    }
    assert select(list(reversed(ITEMS)), INDEX, NOW, 24) == result


def notice(**changes):
    return type(ITEMS[0]).model_validate({**ITEMS[0].model_dump(), **changes})


def test_revision_cases():
    original = notice(url="https://example.org/doc?announcementId=1")
    corrected = notice(id="different", url="https://example.org/doc?announcementId=2")
    mirror = notice(source="other", url=str(original.url) + "&utm_campaign=a#section")
    other_stock = notice(stock_id="SZ.000002", url=original.url)
    items = [original, corrected, mirror, other_stock]
    result = select(items, INDEX, NOW, 24)
    assert len(result.events) == 3
    assert sorted(len(e.origins) for e in result.events) == [1, 1, 2]
    assert result == select(items[::-1], INDEX, NOW, 24)
    rewritten = notice(body="变动后的正文", url=original.url)
    conflict = select([original, rewritten, mirror], INDEX, NOW, 24)
    assert len(conflict.events) == 2 and all(e.conflict for e in conflict.events)
    assert conflict.warnings
    assert len(select([notice(), notice(id="different")], INDEX, NOW, 24).events) == 2


def test_window():
    lower = notice(published_at=NOW - timedelta(hours=24))
    upper = notice(published_at=NOW)
    result = select([lower, upper], INDEX, NOW, 24)
    assert result.events[0].published_at == lower.published_at
    assert result.counts["outside_window"] == 1
    for hours in (0, 169):
        with pytest.raises(ValueError):
            select([], INDEX, NOW, hours)


def test_invalid_line(tmp_path):
    file = tmp_path / "input.jsonl"
    file.write_text((DEMO / "notices.jsonl").read_text().splitlines()[0] + "\n{broken")
    with pytest.raises(ValueError, match="行 2"):
        read_jsonl(file)


@pytest.mark.parametrize(
    "changes",
    [
        {"url": "javascript:alert(1)"},
        {"url": "https://user:pass@some.com"},
        {"published_at": "2026-10-19"},
        {"id": " "},
    ],
)
def test_notice_validation(changes):
    with pytest.raises(ValueError):
        notice(**changes)


def test_mirror_must_not_swallow_revision():
    old = notice(
        source="b", body="净利润50万元。", published_at=NOW - timedelta(hours=3)
    )
    new = notice(
        source="b", body="净利润100万元。", published_at=NOW - timedelta(hours=2)
    )
    mirror = notice(source="a", body=new.body, published_at=new.published_at)
    result = select([mirror, new, old], INDEX, NOW, 24)
    assert [(e.body, len(e.origins)) for e in result.events] == [
        (new.body, 2),
        (old.body, 1),
    ]
    assert all(e.conflict for e in result.events)


def test_numeric_publication_time_is_not_a_timestamp():
    with pytest.raises(ValueError):
        notice(published_at="20261019")
