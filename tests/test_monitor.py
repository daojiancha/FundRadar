import asyncio
import json
from datetime import datetime

import pytest

from fundradar import agent, pipeline, portfolio, studio
from fundradar.models import SHANGHAI
from fundradar.report import save


def run(coro):
    return asyncio.run(coro)


def test_profiles(tmp_path):
    settings = {
        "stocks": ["SZ.000333"],
        "public": ["F.161725"],
        "provider": "deepseek",
        "model": "secret",
        "consent": True,
    }

    def call(op, **payload):
        return run(studio.execute(tmp_path, op, payload))

    call("profile_save", name="消费", settings=settings)
    profiles = call("load")["profiles"]
    assert profiles["消费"]["public"] == ["F.161725"]
    assert "secret" not in (tmp_path / "profiles.json").read_text()
    assert not (tmp_path / "config.json").exists()
    with pytest.raises(ValueError):
        call("profile_save", name="消费", settings=settings)
    call("save", settings=settings)
    assert call("load")["settings"]["public"] == ["F.161725"]
    call("profile_delete", name="消费")
    assert not call("load")["profiles"] and (tmp_path / "config.json").exists()


@pytest.mark.parametrize("name", ["../a", "", None, "a" * 25, "__proto__"])
def test_reject_bad_names(tmp_path, name):
    with pytest.raises(ValueError):
        run(studio.execute(tmp_path, "profile_save", {"name": name, "settings": {}}))
    assert not list(tmp_path.iterdir())


def test_public_manager_refresh(tmp_path, monkeypatch):
    cfg = studio.Settings(stocks=[], public=["F.000011"]).config()
    rows = run(agent.Radar().snapshot())[1]
    sample = next(h for h in rows if h.fund_id == "F.000011")
    batch = [
        sample.model_copy(update={"stock_id": f"SH.{600000 + i}"}) for i in range(10)
    ]

    async def fetch(code):
        assert code == "000011"
        return batch, 0

    monkeypatch.setattr(portfolio, "fund_snapshot", fetch)
    assert run(portfolio.refresh(cfg, tmp_path, live=True)) == (batch, [])

    async def skip(code):
        return batch[:-1], 1

    monkeypatch.setattr(portfolio, "fund_snapshot", skip)
    old, warnings = run(portfolio.refresh(cfg, tmp_path, live=True))
    assert old == batch and warnings
    with pytest.raises(ValueError):
        studio.Settings(stocks=[], public=["F.000011"], funds=["F.000011"]).config()


def test_alerts_and_mirrors(tmp_path):
    from fundradar.monitor import publish

    r = pipeline.demo(agent.bundled_config())
    r.mode = "run"

    def store(report):
        folder = publish(report, tmp_path, tmp_path / "config.json")
        return json.loads((folder / "report.json").read_bytes())["new_events"]

    assert len(store(r)) == 3
    assert store(r) == []
    r.events[0].member_keys.append("alternate")
    assert store(r) == []
    r.events[0].member_keys = ["alternate"]
    r.events[1].member_keys = ["different"]
    assert store(r) == [r.events[1].event_key]
    result = run(agent.Radar(root=tmp_path).query("get_new_announcements"))
    assert result["total"] == 1
    assert result["items"][0]["event_id"] == r.events[1].event_key


def test_failed_report_does_not_consume_alerts(tmp_path, monkeypatch):
    from fundradar import monitor

    r = pipeline.demo(agent.bundled_config())
    r.mode = "run"
    with monkeypatch.context() as m:

        def fail(*args):
            raise OSError("disk")

        m.setattr(monitor, "save", fail)
        with pytest.raises(OSError):
            monitor.publish(r, tmp_path, tmp_path / "cfg")
    monitor.publish(r, tmp_path, tmp_path / "cfg")
    assert len(r.new_events) == 3


def test_old_report_unknown(tmp_path):
    r = pipeline.demo(agent.bundled_config())
    r.mode = "run"
    save(r, tmp_path)
    data = run(agent.Radar(root=tmp_path).query("get_new_announcements"))
    assert data["partial"] and data["status"] == "untracked"


def test_monitor_headless(tmp_path, monkeypatch):
    from fundradar import cli, schedule

    now = datetime(2026, 10, 20, 8, tzinfo=SHANGHAI)
    scheduled = []

    def tick(self, when):
        scheduled.append(self.root)

    monkeypatch.setattr(schedule.Scheduler, "tick", tick)
    monkeypatch.setattr(
        "sys.argv", ["fundradar", "monitor", "--once", "--out", str(tmp_path)]
    )
    assert cli.main() == 1 and not scheduled
    (tmp_path / "config.json").write_text(studio.Settings().config().model_dump_json())
    schedule.Scheduler(tmp_path).save({"enabled": True, "at": "09:00"}, now)
    assert cli.main() == 0 and scheduled == [tmp_path]


def test_profile_limit_and_separate_sources(tmp_path):
    for i in range(20):
        run(
            studio.execute(
                tmp_path,
                "profile_save",
                {"name": f"组合{i}", "settings": {"stocks": ["SH.600001"]}},
            )
        )
    with pytest.raises(studio.Feedback):
        run(
            studio.execute(
                tmp_path,
                "profile_save",
                {"name": "额外", "settings": {"stocks": ["SH.600002"]}},
            )
        )
    assert len(run(studio.execute(tmp_path, "load", {}))["profiles"]) == 20


def test_alerts_are_scoped_and_network_queries_cannot_read_local():
    with pytest.raises(ValueError):
        run(agent.Radar(on_demand=True).query("get_new_announcements"))


def test_alert_history_is_per_config(tmp_path):
    from fundradar.monitor import publish

    r = pipeline.demo(agent.bundled_config())
    r.mode = "run"
    for config, count in [("one", 3), ("one", 0), ("two", 3)]:
        publish(r, tmp_path, tmp_path / config)
        assert len(r.new_events) == count
