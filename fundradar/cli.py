import argparse
import asyncio
import csv
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from filelock import FileLock, Timeout
from pydantic import ValidationError

from .ledger import Ledger
from .pipeline import DEMO_TIME, demo, run
from .report import save


def bundled_config() -> Path:
    package = Path(__file__).resolve().parent
    repo = package.parent / "examples/demo/config.json"
    return repo if repo.is_file() else package / "_demo/config.json"


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="fundradar", description="FundRadar 本地公告早报"
    )
    sub = parser.add_subparsers(required=True, dest="command")
    ui = sub.add_parser("ui", help="启动仅限本机的可视化配置和日报")
    ui.add_argument("--out", type=Path, default=Path(".fundradar/studio"))
    ui.add_argument("--open", action="store_true", help="启动后打开本机浏览器")
    ui.add_argument("--port", type=int, default=8877)
    command = sub.add_parser("demo", help="离线回放 JSONL 公告")
    command.add_argument("--out", type=Path, default=Path(".fundradar"))
    command.add_argument("--config", type=Path, default=bundled_config())
    command.add_argument("--as-of", type=datetime.fromisoformat, default=DEMO_TIME)
    command.add_argument("--hours", type=int, default=24)
    monitor = sub.add_parser("monitor", help="按已授权的本地计划监控，无需启动网页")
    monitor.add_argument("--out", type=Path, default=Path(".fundradar/studio"))
    monitor.add_argument("--once", action="store_true", help="只检查一次到期任务")
    daily = sub.add_parser("run", help="按配置采集公告并生成本地日报")
    daily.add_argument("--config", type=Path, required=True)
    daily.add_argument("--out", type=Path, default=Path(".fundradar"))
    daily.add_argument("--as-of", type=datetime.fromisoformat)
    daily.add_argument("--hours", type=int)
    daily.add_argument(
        "--notify", action="store_true", help="配置启用后向飞书发送批次摘要"
    )
    delivery = sub.add_parser("delivery", help="核对投递状态")
    resolve = delivery.add_subparsers(required=True).add_parser("resolve")
    resolve.add_argument("--config", type=Path, required=True)
    resolve.add_argument("--out", type=Path, required=True)
    resolve.add_argument("--run-id", required=True)
    resolve.add_argument("--status", choices=["sent", "failed"], required=True)
    args = parser.parse_args()
    try:
        if args.command == "monitor":
            from .models import SHANGHAI
            from .schedule import Scheduler

            scheduler = Scheduler(args.out)
            now = datetime.now(SHANGHAI)
            state = scheduler.status(now)
            if not state["plan"]["enabled"] or state["paused"]:
                raise ValueError("请先在网页保存自选并确认启用定时计划")
            if state["missing_hook"]:
                print("飞书地址不可用，仅保存本机日报", file=sys.stderr)
            if args.once:
                scheduler.tick(now)
                latest = scheduler.status(now)["last"]
                changed = latest and latest != state["last"]
                print(latest["result"] if changed else "本次无到期任务")
                if changed:
                    return {"success": 0, "partial": 2, "outage": 3}.get(
                        latest["result"], 1
                    )
                return 0
            print("正在监控，按 Ctrl+C 退出", flush=True)
            try:
                scheduler.loop()
            except KeyboardInterrupt:
                scheduler.stop.set()
            return 0
        if args.command == "ui":
            from .studio import serve

            if not 0 <= args.port <= 65535:
                raise ValueError("端口无效")
            serve(args.out, args.port, open_browser=args.open)
            return 0
        if args.command == "delivery":
            if not (args.out / "delivery.sqlite3").is_file():
                raise ValueError("没有投递账本")
            with (
                FileLock(args.out / ".run.lock", timeout=0),
                Ledger(args.out, args.config) as ledger,
            ):
                ledger.resolve(args.run_id, args.status)
            print("已更新本地投递状态", args.status)
            return 0
        if args.command == "run":
            code, folder = asyncio.run(
                run(
                    args.config,
                    args.as_of,
                    args.hours,
                    args.out,
                    notify=args.notify,
                )
            )
            if code == 3:
                print("来源全部失败 ·", folder / "diagnostics.json", file=sys.stderr)
            else:
                print(folder / "report.md", folder / "report.json")
            if args.notify and code != 3:
                print("投递结果 ·", folder / "delivery.json")
            return code
        report = demo(args.config, args.as_of, args.hours)
        folder = save(report, args.out)
    except (ValueError, OSError, Timeout, csv.Error, sqlite3.Error) as error:
        message = (
            "输入字段不符合规格"
            if isinstance(error, ValidationError)
            else str(error).splitlines()[0]
        )
        print(f"无法生成日报 · {message}", file=sys.stderr)
        return 1
    print(
        f"{len(report.events)} 条公告 · {folder / 'report.md'} · {folder / 'report.json'}"
    )
    return 2 if report.missing_funds else 0


if __name__ == "__main__":
    raise SystemExit(main())
