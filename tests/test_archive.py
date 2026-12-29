import asyncio
from datetime import timedelta

import pytest

from fundradar.cli import bundled_config
from fundradar.pipeline import demo
from fundradar.report import save
from fundradar.studio import execute


def call(root, action, **payload):
    return asyncio.run(execute(root, action, payload))


def test_timeline(tmp_path):
    r = demo(bundled_config())
    r.mode = "run"
    first = save(r, tmp_path)
    for _ in range(10):
        r.as_of += timedelta(days=1)
        save(r, tmp_path)
    save(r, tmp_path, diagnostic=True)
    items = call(tmp_path, "archive")
    assert items["total"] == 11 and len(items["items"]) == 10
    assert call(tmp_path, "archive", page=2)["items"][0]["id"] == first.name
    assert call(tmp_path, "archive", day="2026-10-20")["total"] == 1
    old = call(tmp_path, "read", id=first.name)
    assert old["historical"] and old["markdown"] == (first / "report.md").read_text()
    assert call(tmp_path, "latest")["id"] != first.name
    assert call(tmp_path, "archive", day="2026-12-31")["total"] == 0


@pytest.mark.parametrize(
    "bad", ["../config", "/root", "x" * 45, "20261020T080000-" + "a" * 32]
)
def test_archive_path(tmp_path, bad):
    with pytest.raises(ValueError):
        call(tmp_path, "read", id=bad)


def test_damaged_report_and_symlink(tmp_path):
    report = demo(bundled_config())
    good = save(report, tmp_path)
    other = save(report, tmp_path / "other")
    (tmp_path / "runs" / other.name).symlink_to(other, target_is_directory=True)
    failed = save(report, tmp_path)
    (failed / "report.json").write_text("broken")
    rows = call(tmp_path, "archive")
    assert rows["total"] == 2
    assert sum(bool(x.get("damaged")) for x in rows["items"]) == 1
    assert call(tmp_path, "latest")["id"] == good.name
    with pytest.raises(ValueError):
        call(tmp_path, "read", id=other.name)


def test_welcome(tmp_path):
    assert call(tmp_path, "load")["first"]
    call(tmp_path, "dismiss")
    assert not call(tmp_path, "load")["first"]
    assert not (tmp_path / "config.json").exists()
