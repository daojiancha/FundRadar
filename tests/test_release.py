import json
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_release_contract():
    for filename in [
        "README.md",
        "README.en.md",
        "SECURITY.md",
        "docs/VALIDATION.md",
        "LICENSE",
        "THIRD_PARTY_NOTICES.md",
        ".dockerignore",
        "Dockerfile",
    ]:
        assert (ROOT / filename).is_file()
    for lang in ["README.md", "README.en.md"]:
        doc = (ROOT / lang).read_text()
        for phrase in [
            "--notify",
            "delivery resolve",
            "docs/VALIDATION.md",
            "FUNDRADAR_FEISHU_URL",
            "fundradar demo",
        ]:
            assert phrase in doc
    docker = (ROOT / "Dockerfile").read_text()
    assert "USER 10001" in docker and "uv sync --frozen --no-dev" in docker
    assert "COPY . " not in docker
    assert (ROOT / ".dockerignore").read_text().splitlines()[0] == "**"
    ci = (ROOT / ".github/workflows/test.yml").read_text()
    assert (
        "contents: read" in ci
        and "--disable-socket" in ci
        and "upload-artifact" not in ci
    )
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert metadata["project"]["license"] == "LicenseRef-MITNC-1.0"


def test_packaged_demo(tmp_path):
    subprocess.run(
        ["fundradar", "demo", "--out", str(tmp_path)], cwd=tmp_path, check=True
    )
    data = json.loads(next(tmp_path.glob("runs/*/report.json")).read_text())
    assert [e["id"] for e in data["events"]] == ["a2", "b1", "a1"]


def test_no_private_inputs_tracked():
    if not (ROOT / ".git").exists():
        return
    tracked = subprocess.check_output(
        ["git", "ls-files"], cwd=ROOT, text=True
    ).splitlines()
    assert not any(
        s.startswith((".env", "private/", ".fundradar/")) or ".sqlite" in s
        for s in tracked
    )


def test_image_can_read_example_files():
    docker = (ROOT / "Dockerfile").read_text()
    assert "chmod -R a+rX examples" in docker
    assert (
        "examples/live/shanghai.json"
        in (ROOT / ".github/workflows/test.yml").read_text()
    )


def test_studio_assets():
    from fundradar.studio import WEB

    for name in ("index.html", "app.js", "style.css", "radar.svg"):
        assert (WEB / name).read_text() and "!fundradar/web/" + name in (
            ROOT / ".dockerignore"
        ).read_text()
    assert "pypdfium2" in (ROOT / "pyproject.toml").read_text()
    for market in ["markets", "issuer", "shenzhen"]:
        assert f"!examples/live/{market}.json" in (ROOT / ".dockerignore").read_text()


def test_beta_platforms_and_assets():
    import re

    workflow = (ROOT / ".github/workflows/test.yml").read_text()
    assert "macos" not in workflow.lower()
    assert "windows-latest" in workflow and "ubuntu-latest" in workflow
    for launcher in ("Start-FundRadar.cmd", "Start-FundRadar.sh"):
        assert launcher + " --check" in workflow
    assert "workflow_dispatch" in workflow and "build_desktop" not in workflow
    for name in ["README.md", "README.en.md", "CHANGELOG.md"]:
        doc = (ROOT / name).read_text()
        assert "v0.6.0" in doc and "Beta" in doc
        assert "FundRadar-M7" not in doc and "Start-FundRadar.command" not in doc
    assert (ROOT / "docs/demo.gif").read_bytes().startswith(b"GIF89a")
    for path in [*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md")]:
        for link in re.findall(r"\]\(([^)\s]+)\)", path.read_text(encoding="utf-8")):
            if link.startswith(("https://", "http://", "#", "mailto:")):
                continue
            assert (path.parent / link.split("#")[0]).exists(), (path, link)


def test_public_demo_matches_quickstart():
    from fundradar.cli import bundled_config
    from fundradar.pipeline import demo

    r = demo(bundled_config())
    matching = [e for e in r.events if any(h.fund_id == "F.000022" for h in e.holdings)]
    assert len(r.events) == 3 and len(matching) == 1
    assert not matching[0].direct
    assert sorted(h.weight_pct for h in matching[0].holdings) == [6, 8]


def test_bootstrap_archive_validation():
    import runpy
    from io import BytesIO
    from zipfile import ZipFile

    import pytest

    install = runpy.run_path(str(ROOT / "tools/install.py"))
    for entry in ["fundradar/../a.py", "fundradar/wrong.py", "fundradar/bad\\path.py"]:
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr(install["PREFIX"] + entry, b"fake")
        with pytest.raises(ValueError):
            install["verified_files"](buf.getvalue())
