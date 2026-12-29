import sys
from pathlib import Path

from fundradar import cli, studio

ROOT = Path(__file__).resolve().parents[1]


def test_auto_browser(monkeypatch, tmp_path):
    calls = []

    def start(out, port, *, open_browser):
        calls.append((out, port, open_browser))

    monkeypatch.setattr(studio, "serve", start)
    monkeypatch.setattr(
        sys,
        "argv",
        ["fundradar", "ui", "--port", "0", "--open", "--out", str(tmp_path)],
    )
    assert cli.main() == 0
    assert calls == [(tmp_path, 0, True)]


def test_one_click_files():
    for name in ("Start-FundRadar.sh", "Start-FundRadar.cmd"):
        script = (ROOT / name).read_text()
        for part in [
            "--port 0",
            "--open",
            "--frozen",
            "--no-dev",
            "--check",
        ]:
            assert part in script
        assert "bypass" not in script.lower()
    win = (ROOT / "Start-FundRadar.cmd").read_text()
    assert "https://files.pythonhosted.org/" in win and "0.13.9" in win
    assert "--extra ocr" in win
    assert "Get-FileHash" not in win
    assert "[System.Security.Cryptography.SHA256]::Create()" in win
    assert "ComputeHash" in win and "-ne $env:CHECKSUM" in win
    assert win.index("ComputeHash") < win.index("tar.exe")
    assert "|| goto fail" in next(
        line for line in win.splitlines() if "ComputeHash" in line
    )
    assert (ROOT / "tools/check_launch.py").is_file()


def test_supported_source_launchers():
    win = (ROOT / "Start-FundRadar.cmd").read_text()
    assert "ARM64" not in win and "AMD64" in win
    assert "--no-dev" in win and "--frozen" in win
    assert "if /i" in win and "tools\\check_launch.py" in win
    assert not (ROOT / "Start-FundRadar.command").exists()
    linux = ROOT / "Start-FundRadar.sh"
    assert linux.read_bytes().startswith(b"#!/bin/sh\n")
    assert "--check" in linux.read_text()


def test_linux_launcher_isolated(tmp_path):
    import os
    import subprocess

    if sys.platform != "linux":
        return
    folder = tmp_path / "中文 空格"
    folder.mkdir()
    launch = folder / "Start-FundRadar.sh"
    launch.write_bytes((ROOT / launch.name).read_bytes())
    uv = folder / "uv"
    uv.write_text(
        '#!/bin/sh\nset -eu\ntest "$UV_PROJECT_ENVIRONMENT" = .fundradar/runtime\n'
        'echo "$@" > sync.txt\nmkdir -p .fundradar/runtime/bin\n'
        "cp fake .fundradar/runtime/bin/python\ncp fake .fundradar/runtime/bin/fundradar\n"
    )
    fake = folder / "fake"
    fake.write_text('#!/bin/sh\necho "$@" > invocation.txt\n')
    for script in [uv, fake]:
        script.chmod(0o700)
    for args, expected in [
        ([], "ui --port 0 --open"),
        (["--check"], "-I tools/check_launch.py"),
    ]:
        subprocess.run(
            ["sh", launch, *args],
            cwd=tmp_path,
            env=dict(os.environ, PATH=f"{folder}:/usr/bin:/bin"),
            check=True,
        )
        assert (folder / "invocation.txt").read_text().strip() == expected
        assert (
            "sync --frozen --no-dev --python 3.12" in (folder / "sync.txt").read_text()
        )
