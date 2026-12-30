"""Private, loopback-only configuration and report UI. Never serves a directory."""

import asyncio
import base64
import json
import os
import re
import secrets
from contextlib import nullcontext
from datetime import datetime
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Literal

import httpx
from filelock import FileLock, Timeout
from pydantic import Field, StrictBool

from . import archive
from .cli import bundled_config
from .documents import ocr_ready, read_pdf, verify_text
from .models import SHANGHAI, AIOptions, Config, FundId, Model, StockId, Watch
from .pipeline import demo, run
from .report import render
from .schedule import Scheduler, write_json

WEB = Path(__file__).with_name("web")


class Settings(Model):
    stocks: list[StockId] = Field(
        default_factory=lambda: ["SH.600519", "SH.600036", "SH.601318"], max_length=20
    )
    public: list[FundId] = Field(default_factory=list, max_length=5)
    bosera: list[FundId] = Field(default_factory=list, max_length=5)
    chinaamc: list[FundId] = Field(default_factory=list, max_length=5)
    funds: list[FundId] = Field(default_factory=list, max_length=5)
    ocr: StrictBool = False
    issuer_pdf: StrictBool = False
    pdf: StrictBool = False
    hours: Literal[24, 72, 168] = 24
    provider: Literal["rules", "deepseek", "qwen", "ollama"] = "rules"
    model: str = ""
    consent: StrictBool = False

    def options(self):
        if self.provider == "rules":
            return AIOptions()
        if self.model.strip().lower().startswith(("sk-", "sk_", "bearer ")):
            raise Feedback("模型名称疑似密钥，请将密钥填入单独的 API Key 栏")
        return AIOptions(
            provider=self.provider,
            enabled=True,
            model=self.model,
            allow_remote=self.consent,
        )

    def config(self):
        if any(not s.startswith(("SH.6", "SZ.00", "SZ.30")) for s in self.stocks):
            raise ValueError("可视化模式支持沪深 A 股")
        return Config(
            watch=Watch(
                stocks=self.stocks,
                funds=self.funds + self.chinaamc + self.bosera + self.public,
            ),
            sync_efunds=self.funds,
            sync_chinaamc=self.chinaamc,
            sync_public=self.public,
            sync_bosera=self.bosera,
            sources=[{"kind": "sse_watch"}, {"kind": "szse_watch"}],
            ocr=self.ocr,
            issuer_pdf=self.issuer_pdf,
            fetch_pdf=self.pdf,
            ai=self.options(),
            lookback_hours=self.hours,
        )

    @classmethod
    def load(cls, path):
        if not path.exists():
            return cls()
        cfg = Config.model_validate_json(path.read_bytes())
        return cls(
            stocks=cfg.watch.stocks,
            funds=cfg.sync_efunds,
            chinaamc=cfg.sync_chinaamc,
            public=cfg.sync_public,
            bosera=cfg.sync_bosera,
            ocr=cfg.ocr,
            issuer_pdf=cfg.issuer_pdf,
            pdf=cfg.fetch_pdf,
            hours=cfg.lookback_hours,
            provider=cfg.ai.provider if cfg.ai.enabled else "rules",
            model=cfg.ai.model if cfg.ai.enabled else "",
            consent=cfg.ai.allow_remote,
        )


ASSETS = {"stocks", "funds", "public", "chinaamc", "bosera"}


def _profile_name(name):
    if (
        not isinstance(name, str)
        or not re.fullmatch(r"[A-Za-z0-9一-鿿][A-Za-z0-9一-鿿 _-]{0,23}", name)
        or name.strip() != name
    ):
        raise Feedback(
            "组合名请使用 1 至 24 位中文、字母或数字，可包含空格、横线和下划线"
        )
    return name


def _profiles(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_bytes())
    return {
        _profile_name(k): Settings.model_validate(v).model_dump(include=ASSETS)
        for k, v in data.items()
    }


class Feedback(ValueError):
    """Fixed, displayable error. Never include request data or upstream errors."""


def _import(root, payload):
    latest = archive.latest(root)
    if not latest:
        raise Feedback("请先生成一份日报")
    rows = latest["report"]["events"]
    url = next(
        (e["url"] for e in rows if e["url"] == payload["url"] and not e["conflict"]),
        None,
    )
    if not url:
        raise Feedback("请在最新日报中选择无冲突的原文")
    data = base64.b64decode(payload["data"], validate=True)
    scans = []
    if data.startswith(b"%PDF-"):
        try:
            text, scans = read_pdf(data, Settings.load(root / "config.json").ocr)
            verify_text(text, next(e["stock_id"] for e in rows if e["url"] == url))
        except ValueError:
            raise Feedback("无法提取 PDF，请检查文本层或改用 UTF-8 文本") from None
    else:
        if len(data) > 2_000_000 or b"\x00" in data:
            raise Feedback("仅接受 2 MB 以内的 UTF-8 文本或 8 MB 以内的 PDF")
        text = data.decode("utf-8-sig").strip()
    if not text:
        raise Feedback("文件中没有可读正文")
    suffix = (
        ".ocrtext" if scans else ".pdftext" if data.startswith(b"%PDF-") else ".txt"
    )
    path = root / "documents" / (sha256(url.encode()).hexdigest() + suffix)
    path.parent.mkdir(exist_ok=True)
    write_json(path, text)
    return {"ok": True}


async def execute(root: Path, action: str, payload: dict, scheduler=None) -> dict:
    if action in ("schedule", "save_schedule"):
        scheduler = scheduler or Scheduler(root)
        now = datetime.now(SHANGHAI)
        if action == "schedule":
            return scheduler.status(now)
        payload = payload.copy()
        revision = payload.pop("revision", "")
        if payload.get("enabled") and revision != scheduler.status(now)["revision"]:
            raise Feedback("配置或通知设置已变更，请刷新状态并重新确认")
        try:
            return scheduler.save(payload, now)
        except ValueError as exc:
            if str(exc) in {
                "请先保存雷达配置",
                "请确认接收范围并提供有效的飞书机器人地址",
            }:
                raise Feedback(str(exc)) from None
            raise Feedback("请检查定时设置") from None
    if action == "quarters":
        from .quarters import query

        if payload.get("demo") is True:
            return await query(payload.get("fund_code"), "demo")
        if payload.get("network") is not True:
            raise Feedback("请先确认联网查询")
        return await query(payload.get("fund_code"), "on_demand")
    if action == "preview_digest":
        from .ledger import digest

        return {"text": digest(demo(bundled_config()).events, False)}
    path = root / "config.json"
    profiles_path = root / "profiles.json"
    if action in ("profile_save", "profile_delete"):
        name = _profile_name(payload.get("name"))
        profiles = _profiles(profiles_path)
        if action == "profile_save":
            if name in profiles or len(profiles) >= 20:
                raise Feedback("组合已存在或已达到 20 个组合，请使用新名称或移除旧组合")
            preset = Settings.model_validate(payload["settings"])
            preset.config()
            profiles[name] = preset.model_dump(include=ASSETS)
        elif name in profiles:
            del profiles[name]
        else:
            raise Feedback("找不到组合，请刷新页面")
        write_json(profiles_path, json.dumps(profiles, ensure_ascii=False))
        return {"profiles": profiles}
    if action == "load":
        return {
            "profiles": _profiles(profiles_path),
            "settings": Settings.load(path).model_dump(),
            "first": not path.exists() and not (root / "welcome.done").exists(),
            "ocr_ready": ocr_ready(),
            "pdf_engine": "PDFium",
            "keys": {
                "deepseek": bool(os.getenv("DEEPSEEK_API_KEY")),
                "qwen": bool(os.getenv("DASHSCOPE_API_KEY")),
            },
        }
    if action == "dismiss":
        (root / "welcome.done").touch()
        return {"ok": True}
    if action == "demo":
        report = demo(bundled_config())
        return {"report": report.model_dump(mode="json"), "markdown": render(report)}
    if action == "latest":
        return archive.latest(root)
    if action == "archive":
        return archive.listing(
            root, day=payload.get("day", ""), page=payload.get("page", 1)
        )
    if action == "read":
        try:
            return archive.read(root, payload.get("id"))
        except (OSError, ValueError, RuntimeError):
            raise Feedback("此份日报已移动或损坏") from None
    if action == "import":
        return _import(root, payload)
    if action not in ("save", "run", "test"):
        raise ValueError("未知操作")
    settings = Settings.model_validate(payload["settings"])
    key = payload.get("key", "")
    if (
        not isinstance(key, str)
        or len(key) > 1024
        or (key and (not key.isascii() or not key.isprintable()))
    ):
        raise Feedback("请检查 API Key 格式")
    ai = settings.options()
    if action in ("test", "run") and ai.enabled and ai.provider != "ollama":
        from .bridge.ai import REMOTE

        if not key.strip() and not os.getenv(REMOTE[ai.provider][1]):
            raise Feedback("请先填写 API Key，或切换到本地规则")
    if action == "test":
        from .bridge.ai import choose_evidence

        ai._session_key = key
        try:
            async with asyncio.timeout(15):
                response = await choose_evidence(
                    ["示例公司发布业绩预告。"], "profit_basis", options=ai
                )
            if response.sentence_ids != [1] or response.topic != "profit_basis":
                raise ValueError
        except httpx.HTTPStatusError as exc:
            raise Feedback(
                f"模型服务返回 HTTP {exc.response.status_code}，请核对密钥、模型和额度"
            ) from None
        except Exception:  # noqa: BLE001 - never expose credentials or upstream exception text
            raise Feedback("连接失败或选句格式无效，请检查服务、模型和网络") from None
        return {"ok": True}
    cfg = settings.config()
    root.mkdir(parents=True, exist_ok=True)
    write_json(path, cfg.model_dump_json(indent=2))
    if action == "save":
        return {"ok": True}
    code, folder = await run(
        path, None, settings.hours, root, model_key=key, document_dir=root / "documents"
    )
    if code == 3:
        raise Feedback("本次公告来源全部失败，请检查网络或稍后再试。已保留上次日报。")
    return archive.read(root, folder.name, historical=False) | {"code": code}


def permitted(headers, port, token):
    address = f"127.0.0.1:{port}"
    return (
        headers.get("Host") == address
        and headers.get("Origin") == "http://" + address
        and headers.get("X-FundRadar") == token
        and headers.get("Content-Type") == "application/json"
    )


def serve(root: Path, port: int, *, open_browser: bool = False):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    scheduler = Scheduler(root)
    token = secrets.token_hex(32)
    assets = {
        "/": ("index.html", "text/html"),
        "/radar.svg": ("radar.svg", "image/svg+xml"),
        "/app.js": ("app.js", "text/javascript"),
        "/style.css": ("style.css", "text/css"),
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def reply(self, status, data, mime="application/json"):
            body = (
                json.dumps(data, ensure_ascii=False) if isinstance(data, dict) else data
            ).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'",
            )
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if (
                self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"
                or self.path not in assets
            ):
                return self.reply(404, {})
            name, mime = assets[self.path]
            self.reply(
                200,
                (WEB / name).read_text(encoding="utf-8").replace("__CSRF__", token),
                mime,
            )

        def do_POST(self):
            if not permitted(
                self.headers, self.server.server_port, token
            ) or not self.path.startswith("/api/"):
                return self.reply(403, {})
            try:
                length = int(self.headers["Content-Length"])
                if not 0 < length <= 11_000_000 or self.headers.get(
                    "Transfer-Encoding"
                ):
                    return self.reply(413, {})
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise TypeError
                # Atomic file publication keeps read-only views available during a long run.
                readonly = self.path in {
                    "/api/load",
                    "/api/schedule",
                    "/api/latest",
                    "/api/archive",
                    "/api/read",
                    "/api/demo",
                    "/api/preview_digest",
                }
                lock = (
                    nullcontext()
                    if readonly
                    else FileLock(root / ".studio.lock", timeout=0)
                )
                with lock:
                    if self.path == "/api/quit":
                        scheduler.stop.set()
                        self.reply(200, {"ok": True})
                        Thread(target=self.server.shutdown, daemon=True).start()
                        return
                    data = asyncio.run(execute(root, self.path[5:], payload, scheduler))
            except Feedback as exc:
                return self.reply(400, {"error": str(exc)})
            except Timeout:
                return self.reply(409, {"error": "有任务正在运行，请稍后重试"})
            except Exception:  # noqa: BLE001 - never expose credentials or upstream exception text
                return self.reply(
                    400, {"error": "请检查自选、模型设置、文件格式和输出目录权限"}
                )
            self.reply(200, data)

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(
            f"FundRadar · http://127.0.0.1:{server.server_port} · Ctrl+C 停止",
            flush=True,
        )
        if open_browser:
            import webbrowser

            Thread(
                target=webbrowser.open,
                args=(f"http://127.0.0.1:{server.server_port}/",),
                daemon=True,
            ).start()
        worker = Thread(target=scheduler.loop, name="daily-reports")
        worker.start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            scheduler.stop.set()
            worker.join()
