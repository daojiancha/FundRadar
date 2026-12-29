import asyncio
import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from fundradar import schedule, studio
from fundradar.models import SHANGHAI

NOW = datetime(2026, 12, 25, 7, 50, tzinfo=SHANGHAI)
HOOK = "https://open.feishu.cn/open-apis/bot/v2/hook/fiction-test-0123456789"


@pytest.fixture()
def job(tmp_path, monkeypatch):
    monkeypatch.delenv("FUNDRADAR_FEISHU_URL", raising=False)
    settings = studio.Settings(
        stocks=["SZ.000333"], provider="deepseek", model="deepseek-flash", consent=True
    )
    (tmp_path / "config.json").write_text(settings.config().model_dump_json())
    calls = []

    async def run(path, cutoff, hours, out, **kw):
        calls.append(kw)
        folder = out / "runs" / "20261225T080000-00000000000000000000000000000000"
        folder.mkdir(exist_ok=True, parents=True)
        return 0, folder

    monkeypatch.setattr(schedule, "run", run)
    return SimpleNamespace(s=schedule.Scheduler(tmp_path), root=tmp_path, calls=calls)


def test_off_and_daily_claim(job):
    s = job.s
    assert not s.status(NOW)["plan"]["enabled"]
    s.tick(NOW)
    s.save({"enabled": True, "at": "08:00"}, NOW)
    assert s.status(NOW)["next"].startswith("2026-12-25T08:00")
    s.tick(NOW)
    assert not job.calls
    s.tick(NOW + timedelta(minutes=10))
    schedule.Scheduler(job.root).tick(NOW + timedelta(hours=3))
    assert len(job.calls) == 1
    assert not job.calls[0]["prepared"].ai.enabled and not job.calls[0]["notify"]
    assert s.status(NOW)["last"]["result"] == "success"
    s.tick(NOW + timedelta(days=2, hours=3))
    assert len(job.calls) == 2
    s.save({"enabled": False}, NOW)
    s.tick(NOW + timedelta(days=3, hours=3))
    assert len(job.calls) == 2


def test_weekdays_and_change(job):
    now = NOW + timedelta(hours=1)
    job.s.save({"enabled": True, "weekdays": True}, now)
    assert job.s.status(now)["next"].startswith("2026-12-28T08:00")
    job.s.tick(now)
    job.s.tick(now + timedelta(days=2))
    assert not job.calls
    (job.root / "config.json").write_text(studio.Settings().config().model_dump_json())
    assert job.s.status(now)["paused"]
    job.s.tick(now + timedelta(days=3))
    assert not job.calls


@pytest.mark.parametrize(
    "invalid",
    [
        {"at": "24:00"},
        {"at": "9:05"},
        {"at": "12:345"},
        {"enabled": "yes"},
        {"notify": True},
        {"notify": True, "consent": True, "webhook": "https://example.org/bad"},
    ],
)
def test_invalid(job, invalid):
    with pytest.raises(ValueError):
        job.s.save({"enabled": True} | invalid, NOW)


def test_private_hook(job):
    job.s.save({"enabled": True, "notify": True, "webhook": HOOK, "consent": True}, NOW)
    assert HOOK not in json.dumps(job.s.status(NOW))
    assert all(HOOK not in p.read_text() for p in job.root.glob("*.json"))
    job.s.tick(NOW + timedelta(hours=1))
    assert job.calls[0]["webhook_url"] == HOOK
    restarted = schedule.Scheduler(job.root)
    assert restarted.status(NOW)["missing_hook"]
    restarted.tick(NOW + timedelta(days=1, hours=1))
    assert not job.calls[-1]["notify"]


def test_interrupted_once(job, monkeypatch):
    def bad(*args, **kwargs):
        job.calls.append("error")
        raise ValueError(HOOK)

    monkeypatch.setattr(schedule, "run", bad)
    job.s.save({"enabled": True}, NOW)
    job.s.tick(NOW + timedelta(hours=2))
    job.s.tick(NOW + timedelta(hours=3))
    assert job.calls == ["error"]
    assert job.s.status(NOW)["last"]["result"] == "failed"
    assert HOOK not in (job.root / "schedule.json").read_text()


def test_demo_preview_no_send(tmp_path):
    data = asyncio.run(studio.execute(tmp_path, "preview_digest", {}))
    assert "新公告" in data["text"] and not list(tmp_path.iterdir())


def test_cross_tab_consent(job):
    async def post(action, payload):
        return await studio.execute(job.root, action, payload, job.s)

    status = asyncio.run(post("schedule", {}))
    (job.root / "config.json").write_text(studio.Settings().config().model_dump_json())
    with pytest.raises(studio.Feedback, match="刷新"):
        asyncio.run(
            post("save_schedule", {"enabled": True, "revision": status["revision"]})
        )
    assert not job.s.status(NOW)["plan"]["enabled"]


def test_restarted_endpoint_change(job, monkeypatch):
    monkeypatch.setenv("FUNDRADAR_FEISHU_URL", HOOK)
    job.s.save({"enabled": True, "notify": True, "consent": True}, NOW)
    monkeypatch.setenv("FUNDRADAR_FEISHU_URL", HOOK + "changed")
    restarted = schedule.Scheduler(job.root)
    assert restarted.status(NOW)["missing_hook"]
    restarted.tick(NOW + timedelta(hours=2))
    assert not job.calls[0]["notify"]
    assert restarted.status(NOW)["last"]["delivery"] == "unavailable"


def test_scheduled_delivery_pipeline(job, monkeypatch):
    import httpx
    from src.services import webhook

    from fundradar import pipeline
    from fundradar.models import Batch, Notice

    sent = []

    async def request(client, method, url, **kw):
        sent.append((url, json.loads(kw["content"])))
        return httpx.Response(200, json={"code": 0}, request=httpx.Request(method, url))

    published = datetime.now(SHANGHAI) - timedelta(minutes=1)

    async def collect(config, index, since, until):
        assert not config.ai.enabled
        return [
            Batch(
                source="test",
                coverage=index.targets,
                status="success",
                items=[
                    Notice(
                        source="test",
                        stock_id="SZ.000333",
                        id="mock",
                        title="虚构测试公告",
                        url="https://example.org/a",
                        published_at=published,
                    )
                ],
            )
        ]

    monkeypatch.setattr(schedule, "run", pipeline.run)
    monkeypatch.setattr(pipeline, "collect", collect)
    monkeypatch.setattr(webhook, "safe_request", request)
    job.s.save({"enabled": True, "notify": True, "webhook": HOOK, "consent": True}, NOW)
    job.s.tick(NOW + timedelta(hours=1))
    assert job.s.status(NOW)["last"]["delivery"] == "sent"
    job.s.tick(NOW + timedelta(days=1, hours=1))
    assert job.s.status(NOW)["last"]["delivery"] == "skipped"
    assert len(sent) == 1 and sent[0][0] == HOOK
    assert "虚构测试公告" in sent[0][1]["content"]["text"]
    assert len(list(job.root.glob("runs/*/report.json"))) == 2
    assert all(
        HOOK.encode() not in p.read_bytes() for p in job.root.rglob("*") if p.is_file()
    )
