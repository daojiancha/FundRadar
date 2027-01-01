import subprocess
import sys

import pytest

from fundradar import installer, onboard
from fundradar.studio import Settings


def invoke(root, *args):
    return onboard.run(root, list(args))


def test_setup_and_offline_answer(tmp_path):
    assert invoke(tmp_path, "setup")["fictional"]
    assert invoke(tmp_path, "ask", "基金 000022 的持仓公司发了什么公告？")["total"] == 1
    assert not list(tmp_path.iterdir())


def test_first_use_config(tmp_path):
    args = ("configure", "--stock", "000333", "--fund", "161725")
    assert invoke(tmp_path, *args, "--dry-run")["preview"]
    assert not list(tmp_path.iterdir())
    assert invoke(tmp_path, *args)["created"]
    assert not invoke(tmp_path, *args)["created"]
    cfg = tmp_path / "config.json"
    before = cfg.read_bytes()
    settings = Settings.load(cfg)
    assert settings.stocks == ["SZ.000333"] and settings.public == ["F.161725"]
    assert settings.provider == "rules" and not settings.consent
    assert not (tmp_path / "schedule.json").exists()
    with pytest.raises(ValueError):
        invoke(tmp_path, "configure", "--stock", "600519")
    assert cfg.read_bytes() == before
    assert not invoke(tmp_path, "status")["plan"]["enabled"]
    with pytest.raises(ValueError):
        invoke(tmp_path, "schedule", "--at", "09:30")
    assert not (tmp_path / "schedule.json").exists()
    enabled = invoke(tmp_path, "schedule", "--at", "09:30", "--confirm-network")
    assert enabled["plan"]["enabled"] and not enabled["plan"]["notify"]
    assert enabled["next"].endswith("09:30:00+08:00")
    with pytest.raises(ValueError):
        invoke(tmp_path, "schedule", "--at", "08:30", "--confirm-network")
    assert not invoke(tmp_path, "pause")["plan"]["enabled"]


@pytest.mark.parametrize(
    "options",
    [[], ["--fund", "16172"], ["--stock", "910001"], ["--fund", "００００２２"]],
)
def test_invalid_configuration_rejected(tmp_path, options):
    with pytest.raises(ValueError):
        invoke(tmp_path, "configure", *options)
    assert not (tmp_path / "config.json").exists()


def test_keeps_unrecognized_config(tmp_path):
    path = tmp_path / "config.json"
    path.write_bytes(b"custom")
    with pytest.raises(ValueError):
        invoke(tmp_path, "configure", "--fund", "000022")
    assert path.read_bytes() == b"custom"


def test_schedule_needs_config(tmp_path):
    with pytest.raises(ValueError):
        invoke(tmp_path, "schedule", "--at", "09:30", "--confirm-network")
    assert not (tmp_path / "schedule.json").exists()


def test_shared_skill_stays_intact(tmp_path):
    target = tmp_path / ".agents/skills/fundradar"
    target.mkdir(parents=True)
    (target / "SKILL.md").write_bytes(installer.skill_bytes())
    (target / "LICENSE").write_bytes(installer.skill_file("LICENSE"))
    link = tmp_path / ".openclaw/skills/fundradar"
    link.parent.mkdir(parents=True)
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("symlink unavailable")
    for remove in (False, True):
        with pytest.raises(ValueError):
            installer.change("openclaw", tmp_path, [], remove=remove)
        cfg, _ = installer.change(
            "openclaw", tmp_path, [], remove=remove, mcp_only=True
        )
        assert ("fundradar" in cfg.read_text()) != remove
        assert (target / "SKILL.md").read_bytes() == installer.skill_bytes()
        assert (target / "LICENSE").exists()


def test_codex_managed_externally(tmp_path):
    config, skill = installer.change("codex", tmp_path, [], mcp_only=True)
    assert (
        config.exists() and skill is None and not (tmp_path / ".codex/skills").exists()
    )
    installer.change("codex", tmp_path, [], remove=True, mcp_only=True)
    assert "fundradar" not in config.read_text()


def test_cli_validation_private(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    proc = subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "fundradar.onboard",
            "configure",
            "--fund",
            "private-value",
        ],
        capture_output=True,
        check=False,
    )
    assert proc.returncode and b"private-value" not in proc.stderr
