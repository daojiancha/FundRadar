"""Single-user, in-process schedule. Claim a Shanghai calendar day before I/O."""

import asyncio
import json
import os
from datetime import date, datetime, time, timedelta
from hashlib import sha256
from pathlib import Path
from threading import Event
from uuid import uuid4

from filelock import FileLock, Timeout
from pydantic import Field, StrictBool

from .models import SHANGHAI, AIOptions, Model
from .pipeline import run


class Plan(Model):
    enabled: StrictBool = False
    at: str = Field(default="08:00", pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    weekdays: StrictBool = False
    notify: StrictBool = False


class Result(Model):
    at: datetime
    result: str
    delivery: str = ""
    run_id: str = ""


class State(Model):
    plan: Plan = Field(default_factory=Plan)
    first: date | None = None
    fingerprint: str = ""
    target: str = ""
    last: Result | None = None


def write_json(path, data):
    tmp = path.with_suffix("." + uuid4().hex + ".tmp")
    try:
        tmp.write_text(data, encoding="utf-8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _hash(value):
    return sha256(value.encode()).hexdigest()


def _next(state, now):
    if not state.plan.enabled or not state.first:
        return None
    day = max(state.first, now.date())
    if state.last:
        day = max(day, state.last.at.date() + timedelta(days=1))
    while state.plan.weekdays and day.weekday() >= 5:
        day += timedelta(days=1)
    return datetime.combine(day, time.fromisoformat(state.plan.at), SHANGHAI)


class Scheduler:
    def __init__(self, root: Path):
        self.root = root
        self.path = root / "schedule.json"
        self.config = root / "config.json"
        self.stop = Event()
        self._hook = ""

    def _state(self):
        return (
            State.model_validate_json(self.path.read_bytes())
            if self.path.exists()
            else State()
        )

    def _preset(self):
        # Reconstruct only the supported studio inputs, never a custom feed or local path.
        from .studio import Settings

        if not self.config.is_file():
            return None, ""
        cfg = Settings.load(self.config).config()
        cfg.ai = AIOptions()
        return cfg, _hash(
            cfg.model_dump_json(
                exclude={"sync_public"} if not cfg.sync_public else set()
            )
        )

    def _endpoint(self, state):
        for value in (self._hook, os.getenv("FUNDRADAR_FEISHU_URL", "")):
            if value and state.target == _hash(value):
                return value
        return ""

    def status(self, now):
        state = self._state()
        cfg, signature = self._preset()
        paused = state.plan.enabled and (
            not signature or signature != state.fingerprint
        )
        due = None if paused else _next(state, now.astimezone(SHANGHAI))
        return {
            "revision": _hash(signature + state.plan.model_dump_json() + state.target),
            "plan": state.plan.model_dump(),
            "next": due.isoformat() if due else None,
            "paused": paused,
            "last": state.last.model_dump(mode="json") if state.last else None,
            "missing_hook": state.plan.notify and not self._endpoint(state),
            "has_hook": bool(
                self._endpoint(state) or os.getenv("FUNDRADAR_FEISHU_URL")
            ),
            "watch": cfg.watch.model_dump() if cfg else None,
            "hours": cfg.lookback_hours if cfg else None,
        }

    def save(self, payload, now):
        now = now.astimezone(SHANGHAI)
        state = self._state()
        payload = payload.copy()
        consent = payload.pop("consent", False)
        hook = payload.pop("webhook", "")
        plan = Plan.model_validate(payload)
        cfg, signature = self._preset()
        if plan.enabled and not cfg:
            raise ValueError("请先保存雷达配置")
        if plan.notify:
            from .bridge.feishu import BOT, ENV

            hook = hook or self._endpoint(state) or os.getenv(ENV, "")
            if (
                not plan.enabled
                or consent is not True
                or not isinstance(hook, str)
                or not BOT.fullmatch(hook)
            ):
                raise ValueError("请确认接收范围并提供有效的飞书机器人地址")
        else:
            hook = ""
        state.plan = plan
        state.target = _hash(hook) if hook else ""
        state.fingerprint = signature
        state.first = now.date() + timedelta(
            days=int(now.time() >= time.fromisoformat(plan.at))
        )
        write_json(self.path, state.model_dump_json(indent=2))
        self._hook = hook
        return self.status(now)

    def tick(self, now):
        if not self.path.is_file():
            return
        now = now.astimezone(SHANGHAI)
        with FileLock(self.root / ".studio.lock", timeout=0):
            state = self._state()
            due = _next(state, now)
            if self.stop.is_set() or due is None or due > now:
                return
            cfg, signature = self._preset()
            if not cfg or signature != state.fingerprint:
                return
            endpoint = self._endpoint(state) if state.plan.notify else ""
            cfg.feishu.enabled = bool(endpoint)
            last = Result(at=now, result="claimed")
            state.last = last
            write_json(self.path, state.model_dump_json(indent=2))
            try:
                code, folder = asyncio.run(
                    run(
                        self.config,
                        None,
                        None,
                        self.root,
                        prepared=cfg,
                        notify=bool(endpoint),
                        webhook_url=endpoint,
                        document_dir=self.root / "documents",
                    )
                )
                last.run_id = folder.name
                last.result = {0: "success", 2: "partial", 3: "outage"}.get(
                    code, "failed"
                )
                if endpoint and (folder / "delivery.json").is_file():
                    last.delivery = json.loads((folder / "delivery.json").read_bytes())[
                        "status"
                    ]
                elif state.plan.notify:
                    last.delivery = "unavailable" if not endpoint else "skipped"
            except Exception:  # noqa: BLE001 - never record private inputs
                last.result = "failed"
            write_json(self.path, state.model_dump_json(indent=2))

    def loop(self):
        while not self.stop.is_set():
            try:
                self.tick(datetime.now(SHANGHAI))
            except (Timeout, OSError, ValueError):
                # A busy studio retries on the next tick. Never log private inputs.
                pass
            self.stop.wait(15)
