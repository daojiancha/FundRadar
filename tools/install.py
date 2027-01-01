"""Standalone uv bootstrap. Trust the tagged script, verify runtime inputs before building."""

import hashlib
import os
import re
import subprocess
import sys
import tempfile
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

# SPDX-License-Identifier: LicenseRef-MITNC-1.0
# Copyright (c) 2026 daojiancha and FundRadar contributors
# See https://github.com/daojiancha/FundRadar/blob/v0.7.0-beta/LICENSE
TAG = "v0.7.0-beta"
PREFIX = "FundRadar-" + TAG[1:] + "/"
URL = "https://github.com/daojiancha/FundRadar/archive/refs/tags/" + TAG + ".zip"
DIGEST = "b278ff0408cac40ae347d58a04105b1e83dd08cf665db2e8e4b7c532e874f9b8"
MAX = 12 * 1024 * 1024


def fetch():
    with urlopen(URL, timeout=60) as response:
        if not response.url.startswith("https://"):
            raise ValueError("HTTPS required")
        return response.read(MAX + 1)


def digest(files):
    h = hashlib.sha256()
    for name, data in sorted(files.items()):
        h.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    return h.hexdigest()


def inputs(raw):
    if len(raw) > MAX:
        raise ValueError("Archive too large")
    files = {}
    budget = MAX
    with ZipFile(BytesIO(raw)) as archive:
        for info in archive.infolist():
            if info.is_dir() or not info.filename.startswith(PREFIX):
                continue
            name = info.filename[len(PREFIX) :]
            if name not in {
                "LICENSE",
                "THIRD_PARTY_NOTICES.md",
                "pyproject.toml",
                "uv.lock",
                "skills/fundradar/SKILL.md",
            } and not name.startswith(("fundradar/", "examples/demo/")):
                continue
            budget -= info.file_size
            if (
                budget < 0
                or name in files
                or not all(
                    re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", part)
                    for part in name.split("/")
                )
            ):
                raise ValueError("Unexpected archive entry")
            files[name] = archive.read(info).replace(b"\r\n", b"\n")
    return files


def verified_files(raw):
    files = inputs(raw)
    if digest(files) != DIGEST:
        raise ValueError("FundRadar source SHA256 mismatch")
    return files


def ensure_runtime(home, download=fetch):
    root = home / ".fundradar" / "agents" / TAG
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    ready = root / "ready"
    python = root / (
        "runtime/Scripts/python.exe" if os.name == "nt" else "runtime/bin/python"
    )
    if ready.is_file() and ready.read_text() == DIGEST and python.is_file():
        return python
    lock = root / "installing"
    lock.mkdir()
    try:
        files = verified_files(download())
        with tempfile.TemporaryDirectory() as d:
            for name, data in files.items():
                dest = Path(d) / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(root / "runtime"))
            env.pop("VIRTUAL_ENV", None)
            subprocess.run(
                [
                    "uv",
                    "sync",
                    "--no-config",
                    "--frozen",
                    "--no-dev",
                    "--no-editable",
                    "--python",
                    sys.executable,
                ],
                cwd=d,
                env=env,
                check=True,
            )
        subprocess.run(
            [python, "-I", "-m", "fundradar.agent", "--query", "get_source_status"],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        ready.write_text(DIGEST)
        return python
    finally:
        lock.rmdir()


def main(args):
    if not args or args[0] in ("-h", "--help"):
        print(
            "install.py setup | [remove] codex|workbuddy|openclaw|cursor|claude|vscode [--project DIR] [--on-demand] [--dry-run]"
        )
        return 0
    if args[0] == "setup":
        if len(args) == 3 and args[1] == "--archive":
            archive = Path(args[2])
            if archive.stat().st_size > MAX:
                raise ValueError("Archive too large")
            python = ensure_runtime(Path.home(), archive.read_bytes)
            args = ["setup"]
        elif len(args) == 1:
            python = ensure_runtime(Path.home())
        else:
            raise ValueError("Expected setup [--archive ZIP]")
        return subprocess.call(
            [python, "-I", "-X", "utf8", "-m", "fundradar.onboard", *args]
        )
    if args[0] != "remove":
        args = ["install", *args]
    print(
        f"FundRadar {TAG} | MITNC-1.0 | https://github.com/daojiancha/FundRadar/blob/{TAG}/LICENSE",
        flush=True,
    )
    python = ensure_runtime(Path.home())
    return subprocess.call(
        [python, "-I", "-X", "utf8", "-m", "fundradar.installer", *args]
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
