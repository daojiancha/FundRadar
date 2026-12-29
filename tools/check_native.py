"""Opt-in checks against locally installed clients, without starting a model session."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

from fundradar.agent import TOOLS
from fundradar.installer import change


def check(home, openclaw, workbuddy):
    keep = {
        "PATH",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
        "TEMP",
        "TMP",
        "LANG",
        "LC_ALL",
        "SSL_CERT_FILE",
        "HTTPS_PROXY",
        "HTTP_PROXY",
        "NO_PROXY",
    }
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env.update(
        HOME=str(home),
        USERPROFILE=str(home),
        APPDATA=str(home / "AppData/Roaming"),
        LOCALAPPDATA=str(home / "AppData/Local"),
    )

    def run(*args):
        result = subprocess.run(
            args, env=env, cwd=home, capture_output=True, timeout=120, check=True
        )
        return result.stdout.decode("utf-8")

    if openclaw:
        change("openclaw", home, [])
        probe = json.loads(run("openclaw", "mcp", "probe", "fundradar", "--json"))
        if not {"fundradar__" + name for name in TOOLS} <= set(probe["tools"]):
            raise RuntimeError("OpenClaw did not expose every FundRadar tool")
        if not json.loads(run("openclaw", "skills", "info", "fundradar", "--json"))[
            "eligible"
        ]:
            raise RuntimeError("Skill unavailable")
        print("OpenClaw: Skill eligible, MCP tools found", len(TOOLS))
    if workbuddy:
        config, _ = change("workbuddy", home, [])
        env["CODEBUDDY_CONFIG_DIR"] = str(config.parent)
        result = run("node", str(workbuddy.resolve()), "mcp", "get", "fundradar")
        if not all(k in result for k in ("fundradar", "Connected", "stdio")):
            raise RuntimeError("WorkBuddy CLI connection failed")
        print("WorkBuddy bundled CLI: stdio connected")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--openclaw", action="store_true")
    parser.add_argument(
        "--workbuddy-cli",
        type=Path,
        help="Path to official codebuddy-lite-wb.mjs (uses node from PATH)",
    )
    args = parser.parse_args()
    if not (args.openclaw or args.workbuddy_cli):
        parser.error("Select at least one installed client")
    with tempfile.TemporaryDirectory(prefix="fundradar-native-") as tmp:
        check(Path(tmp), args.openclaw, args.workbuddy_cli)
