"""Install in a persistent Python environment. Never edit unrelated MCP entries."""

import argparse
import hashlib
import json
import os
import sys
import tomllib
from pathlib import Path
from tempfile import NamedTemporaryFile

from .agent import add_options, from_options

# Config path, skills directory, MCP collection key.
CLIENTS = {
    "codex": (".codex/config.toml", ".codex/skills", "mcp_servers"),
    "cursor": (".cursor/mcp.json", ".cursor/skills", "mcpServers"),
    "workbuddy": (".workbuddy/mcp.json", ".workbuddy/skills", "mcpServers"),
    "claude": (".mcp.json", ".claude/skills", "mcpServers"),
    "vscode": (".vscode/mcp.json", ".github/skills", "servers"),
    "openclaw": (".openclaw/openclaw.json", ".openclaw/skills", "mcp.servers"),
}
PROJECT = {"claude", "vscode"}


def skill_bytes():
    path = Path(__file__).with_name("SKILL.md")
    if not path.is_file():
        path = path.parent.parent / "skills/fundradar/SKILL.md"
    return path.read_bytes()


def atomic_write(path, content):
    if content is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(content)
            f.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON keys")
    return obj


def merge(client, original, entry, remove):
    key = CLIENTS[client][2]
    text = original.decode("utf-8-sig") if original is not None else ""
    toml = client == "codex"
    data = (
        tomllib.loads(text)
        if toml
        else (
            json.loads(text, object_pairs_hook=unique) if original is not None else {}
        )
    )
    entries = data
    for part in key.split("."):
        if not isinstance(entries, dict) or not isinstance(
            entries.setdefault(part, {}), dict
        ):
            raise TypeError("Invalid MCP configuration")
        entries = entries[part]
    if "fundradar" in entries:
        current = entries["fundradar"]
        if client == "workbuddy" and isinstance(current, dict):
            current = {"type": "stdio", **current}
        if current != entry:
            raise ValueError(
                "FundRadar entry differs. Remove it with the original runtime and options first."
            )
        if not remove:
            return original
        del entries["fundradar"]
    elif remove:
        return original
    else:
        entries["fundradar"] = entry
    if toml:
        block = "\n[mcp_servers.fundradar]\n" + "".join(
            f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in entry.items()
        )
        if remove and text.count(block) != 1:
            raise ValueError("Edited Codex section. Please review manually.")
        updated = text.replace(block, "", 1) if remove else text + block
        check = tomllib.loads(updated)
        check.setdefault(key, {})
        if check != data:
            raise ValueError("Cannot safely modify this TOML")
        return updated.encode()
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def change(client, base, options, *, remove=False, dry_run=False, codex_home=None):
    cfg, skills, _ = CLIENTS[client]
    if client == "codex" and codex_home is not None:
        base = codex_home
        cfg, skills = "config.toml", "skills"
    config = base / cfg
    skill = base / skills / "fundradar/SKILL.md"
    for path in (config, skill):
        if path.is_symlink() or not path.resolve().is_relative_to(base.resolve()):
            raise ValueError("Unsafe configuration path")
    entry = {
        "command": sys.executable,
        "args": ["-I", "-m", "fundradar.agent", *options],
    }
    if client == "codex":
        entry["tool_timeout_sec"] = 120
        if "--live" in options or "--on-demand" in options:
            entry["env_vars"] = [
                "HTTPS_PROXY",
                "HTTP_PROXY",
                "NO_PROXY",
                "SSL_CERT_FILE",
            ]
    if client in ("vscode", "workbuddy"):
        entry["type"] = "stdio"
    before = config.read_bytes() if config.exists() else None
    previous = skill.read_bytes() if skill.exists() else None
    payload = skill_bytes()
    original = before
    # WorkBuddy rewrites v0.5.0 entries after first connection. Only migrate the
    # exact tagged skill, managed runtime, and otherwise identical arguments.
    if (
        client == "workbuddy"
        and previous
        and before
        and hashlib.sha256(previous).hexdigest()
        == "45e8b5077978d16bbe7391752502a8b306bb2aed03f957ffa5240571a9dd5850"
    ):
        agents = base / ".fundradar" / "agents"
        suffix = Path(sys.executable).relative_to(agents / "v0.5.1-beta")
        if suffix not in (
            Path("runtime/bin/python"),
            Path("runtime/Scripts/python.exe"),
        ):
            raise ValueError("Unrecognized WorkBuddy runtime")
        old = entry | {"command": str(agents / "v0.5.0-beta" / suffix)}
        before = merge(client, before, old, True)
    elif previous not in (None, payload):
        raise ValueError("Existing SKILL.md differs")
    updated = merge(client, before, entry, remove)
    desired = None if remove else payload
    if not dry_run:
        if original != updated:
            atomic_write(config, updated)
        try:
            if previous != desired:
                atomic_write(skill, desired)
        except OSError:
            if original != updated:
                atomic_write(config, original)
            raise
    return config, skill


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "remove", "menu"])
    parser.add_argument("client", choices=CLIENTS, nargs="?")
    parser.add_argument("--project", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    add_options(parser)
    args = parser.parse_args()
    try:
        if args.action == "menu":
            print("安装 FundRadar MCP + Skill · 输入负数卸载对应客户端")
            for i, client in enumerate(CLIENTS, 1):
                print(i, client, "(project)" if client in PROJECT else "(user)")
            choice = int(input("选择客户端，0 取消 / Choose client: "))
            if choice < 0:
                args.action = "remove"
                choice = -choice
            if not 1 <= choice <= len(CLIENTS):
                return
            args.client = list(CLIENTS)[choice - 1]
            if args.client in PROJECT:
                project = input("Existing project directory: ").strip().strip('"')
                if not project:
                    return
                args.project = Path(project)
            print(
                "1 虚构演示（默认）  2 本机最近日报  3 联网查一只股票  4 联网查一只基金  5 按需联网（对话中换代码）"
            )
            print("客户端可能将结果交给云模型。联网会向公开来源查询所选代码。")
            mode = input("选择数据模式 / Data mode: ").strip() or "1"
            if mode == "5":
                args.on_demand = True
            elif mode == "2":
                args.local = Path(".fundradar/studio")
            elif mode in ("3", "4"):
                args.live = True
                args.hours = 168
                if mode == "3":
                    code = input("沪深 A 股六位代码: ").strip()
                    args.stock = [("SH." if code.startswith("6") else "SZ.") + code]
                else:
                    manager = input("1 易方达  2 华夏  3 博时: ").strip()
                    flag = {"1": "efunds", "2": "chinaamc", "3": "bosera"}.get(manager)
                    if not flag:
                        raise ValueError("Unknown fund manager")
                    setattr(args, flag, ["F." + input("基金六位代码: ").strip()])
            elif mode != "1":
                raise ValueError("Unknown mode")
        if not args.client or (args.client in PROJECT) != (args.project is not None):
            parser.error(
                "Choose a client. Only claude and vscode require --project DIR"
            )
        base = (args.project or Path.home()).resolve()
        if not base.is_dir():
            raise ValueError("Directory not found")
        override = os.environ.get("CODEX_HOME")
        radar = from_options(args)
        options = []
        if radar.root:
            options = ["--local", str(radar.root)]
        if radar.on_demand:
            options = ["--on-demand", "--hours", str(radar.hours)]
            if args.pdf:
                options.append("--pdf")
        if radar.live:
            options = ["--live", "--hours", str(args.hours)]
            for flag in ("stock", "efunds", "chinaamc", "bosera"):
                for code in getattr(args, flag):
                    options.extend(["--" + flag, code])
            if args.pdf:
                options.append("--pdf")
        paths = change(
            args.client,
            base,
            options,
            remove=args.action == "remove",
            dry_run=args.dry_run,
            codex_home=Path(override).resolve() if override else None,
        )
        print(
            "Preview"
            if args.dry_run
            else "Removed"
            if args.action == "remove"
            else "Installed",
            args.client,
            radar.mode,
            *paths,
            sep="\n",
        )
        if not args.dry_run and args.action != "remove":
            print("重启客户端，新建对话并输入「用 FundRadar 检查数据来源」。")
    except (TypeError, ValueError, OSError, EOFError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
