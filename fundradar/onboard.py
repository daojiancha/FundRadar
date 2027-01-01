"""Explicit local setup actions for shell-capable Agents. No MCP write tools."""

import argparse
import asyncio
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from filelock import FileLock, Timeout

from .agent import Radar
from .lookup import stock_id
from .models import SHANGHAI
from .schedule import Scheduler, write_json
from .studio import Settings

SAMPLE = "基金 000022 的持仓公司发了什么公告？"


def parser():
    cli = argparse.ArgumentParser(allow_abbrev=False)
    sub = cli.add_subparsers(required=True, dest="action")
    for name in ("setup", "status", "pause", "ui", "monitor"):
        sub.add_parser(name)
    ask = sub.add_parser("ask", allow_abbrev=False)
    ask.add_argument("question")
    ask.add_argument("--on-demand", action="store_true")
    config = sub.add_parser("configure", allow_abbrev=False)
    config.add_argument("--fund", action="append", default=[])
    config.add_argument("--stock", action="append", default=[])
    config.add_argument("--hours", type=int, choices=(24, 72, 168), default=24)
    config.add_argument("--dry-run", action="store_true")
    schedule = sub.add_parser("schedule", allow_abbrev=False)
    schedule.add_argument("--at", required=True)
    schedule.add_argument("--confirm-network", action="store_true")
    return cli


def configure(root, args):
    if not args.fund and not args.stock:
        raise ValueError("请明确指定股票或基金代码")
    if any(not re.fullmatch(r"[0-9]{6}", code) for code in args.fund):
        raise ValueError("基金代码应为六位数字")
    settings = Settings(
        stocks=[stock_id(code) for code in args.stock],
        public=["F." + code for code in args.fund],
        hours=args.hours,
    )
    config = settings.config()
    result = {
        "preview": args.dry_run,
        "created": False,
        "watch": config.watch.model_dump(),
        "hours": args.hours,
    }
    path = root / "config.json"
    content = config.model_dump_json(indent=2)
    if path.is_symlink() or path.exists():
        if path.is_symlink() or path.read_bytes() != content.encode():
            raise ValueError("已有不同配置，请在本机网页核对，未覆盖")
    elif not args.dry_run:
        if Scheduler(root).status(datetime.now(SHANGHAI))["plan"]["enabled"]:
            raise ValueError("已有定时计划，请先在网页核对")
        write_json(path, content)
        result["created"] = True
    return result


def run(root, argv):
    args = parser().parse_args(argv)
    if args.action in ("setup", "ask"):
        sample = args.action == "setup"
        radar = Radar(on_demand=not sample and args.on_demand)
        data = asyncio.run(
            radar.query("ask_fundradar", question=SAMPLE if sample else args.question)
        )
        if sample and not (
            data["fictional"]
            and data["total"] == 1
            and data["items"][0]["mode"] == "title_only"
        ):
            raise ValueError("虚构样本自检未通过")
        return data
    if args.action == "configure" and args.dry_run:
        return configure(root, args)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if args.action == "ui":
        from .studio import serve

        serve(root, 0, open_browser=True)
        return
    scheduler = Scheduler(root)
    if args.action == "monitor":
        if not scheduler.status(datetime.now(SHANGHAI))["plan"]["enabled"]:
            raise ValueError("尚未启用定时计划")
        scheduler.loop()
        return
    with FileLock(root / ".studio.lock", timeout=0):
        if args.action == "configure":
            return configure(root, args)
        now = datetime.now(SHANGHAI)
        state = scheduler.status(now)
        if args.action == "status":
            return state
        if args.action == "pause":
            return scheduler.save(
                {**state["plan"], "enabled": False, "notify": False}, now
            )
        if not args.confirm_network:
            raise ValueError("定时查询需要明确授权联网及时间")
        if state["plan"]["enabled"]:
            raise ValueError("已有定时计划，请核对后暂停再修改")
        return scheduler.save({"enabled": True, "at": args.at, "notify": False}, now)


def main():
    try:
        result = run(Path.home() / ".fundradar/studio", sys.argv[1:])
        if result is not None:
            print(json.dumps(result, ensure_ascii=False))
    except (Timeout, OSError, ValueError) as exc:
        print(
            str(exc)
            if type(exc) is ValueError
            else "配置无效、文件不可访问或正在使用，请核对本机配置",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
