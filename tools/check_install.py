"""Verify release inputs and installation in an isolated home, including reuse and removal."""

import os
import runpy
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


def check():
    script = Path(__file__).with_name("install.py").resolve()
    bootstrap = runpy.run_path(str(script))
    raw = subprocess.check_output(
        [
            "git",
            "archive",
            "--format=zip",
            "--prefix=" + bootstrap["PREFIX"],
            sys.argv[1] if len(sys.argv) > 1 else "HEAD",
        ]
    )
    if "--print-digest" in sys.argv[2:]:
        print(bootstrap["digest"](bootstrap["inputs"](raw)))
        return
    os.environ["PYTHONUTF8"] = "1"
    with tempfile.TemporaryDirectory(prefix="FR 安装 ") as work:
        home = Path(work)
        cfg = home / ".codex"
        os.environ.update(HOME=work, USERPROFILE=work, CODEX_HOME=str(cfg))
        python = bootstrap["ensure_runtime"](home, lambda: raw)

        subprocess.run(
            [
                python,
                "-I",
                "-c",
                """
from importlib.metadata import distribution
dist = distribution("fundradar")
assert dist.metadata["License-Expression"] == "LicenseRef-MITNC-1.0"
assert set(dist.metadata.get_all("License-File")) == {"LICENSE", "THIRD_PARTY_NOTICES.md"}
assert dist.metadata["Author"] == "daojiancha"
assert "NO CLAUDE EXCLUSION" in dist.read_text("licenses/LICENSE")
assert "Thysrael" in dist.read_text("licenses/THIRD_PARTY_NOTICES.md")
""",
            ],
            cwd=work,
            check=True,
        )

        def invoke(*args):
            subprocess.run(
                ["uv", "run", "--no-project", "--python", "3.12", script, *args],
                check=True,
                cwd=work,
                timeout=90,
            )

        invoke("codex", "--on-demand")
        invoke("codex", "--on-demand")
        config = cfg / "config.toml"
        entry = tomllib.loads(config.read_text(encoding="utf-8"))["mcp_servers"][
            "fundradar"
        ]
        assert (
            Path(entry["command"]).samefile(python) and "--on-demand" in entry["args"]
        )
        skill = cfg / "skills/fundradar/SKILL.md"
        license_file = skill.with_name("LICENSE")
        assert license_file.read_bytes() == bootstrap["verified_files"](raw)["LICENSE"]
        assert "compare_fund_holdings" in skill.read_text(encoding="utf-8")
        subprocess.run(
            [entry["command"], *entry["args"], "--query", "get_source_status"],
            cwd=work,
            check=True,
        )
        invoke("remove", "codex", "--on-demand")
        assert (
            not skill.exists()
            and not license_file.exists()
            and "fundradar" not in config.read_text()
        )
        print("Verified source, persistent installation, reuse and uninstall")


if __name__ == "__main__":
    check()
