"""Check distribution boundaries, including installations outside the source tree."""

import hashlib
import tomllib
from pathlib import Path

import pytest

from fundradar import installer

ROOT = Path(__file__).resolve().parents[1]
SPDX = "LicenseRef-MITNC-1.0"
NOTICE = "Copyright (c) 2026 daojiancha and FundRadar contributors"


def test_frozen_license_and_third_party_rights():
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert text.count(NOTICE) == 1
    template = text.replace(NOTICE, "Copyright (c) 2026 The Shop")
    assert (
        hashlib.sha256(template.encode()).hexdigest()
        == "2090f6c6012b88de074e5c60de0a0fcd54bccae4b6250be747ebe0e90c9dfb71"
    )
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    for name in ("Thysrael", "Anthropic, PBC"):
        assert name in notices
    assert notices.count("MIT License") >= 2


def test_public_metadata():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert project["license"] == SPDX
    assert project["authors"][0]["name"] == "daojiancha"
    tag = "v" + project["version"] + "-beta"
    for path in (
        "README.md",
        "README.en.md",
        "CONTRIBUTING.md",
        "docs/LICENSING.md",
        "docs/COMMUNITY.md",
    ):
        text = (ROOT / path).read_text(encoding="utf-8")
        assert "MITNC-1.0" in text and "daojiancha" in text
    cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert f"/blob/{tag}/LICENSE" in cff and "daojiancha" in cff
    skill = (ROOT / "skills/fundradar/SKILL.md").read_text(encoding="utf-8")
    assert f"license: {SPDX}\n" in skill
    assert f"version: {tag[1:]}\n" in skill
    assert (ROOT / "skills/fundradar/LICENSE").read_bytes() == (
        ROOT / "LICENSE"
    ).read_bytes()


@pytest.mark.parametrize("client", installer.CLIENTS)
def test_license_installed_and_removed(tmp_path, client):
    _, skill = installer.change(client, tmp_path, [])
    path = skill.with_name("LICENSE")
    assert path.read_bytes() == (ROOT / "LICENSE").read_bytes()
    installer.change(client, tmp_path, [], remove=True, dry_run=True)
    assert path.exists()
    installer.change(client, tmp_path, [], remove=True)
    assert not path.exists()


@pytest.mark.parametrize("remove", [True, False])
def test_modified_license_is_preserved(tmp_path, remove):
    config, skill = installer.change("cursor", tmp_path, [])
    path = skill.with_name("LICENSE")
    path.write_bytes(b"private terms")
    before = config.read_bytes()
    with pytest.raises(ValueError):
        installer.change("cursor", tmp_path, [], remove=remove)
    assert (
        config.read_bytes() == before
        and skill.exists()
        and path.read_bytes() == b"private terms"
    )


def test_license_failure_rolls_back(tmp_path, monkeypatch):
    write = installer.atomic_write

    def fail_license(path, data):
        if path.name == "LICENSE":
            raise OSError
        write(path, data)

    monkeypatch.setattr(installer, "atomic_write", fail_license)
    with pytest.raises(OSError):
        installer.change("cursor", tmp_path, [])
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


def test_skill_distribution(tmp_path):
    import runpy
    from zipfile import ZipFile

    package = runpy.run_path(str(ROOT / "tools/package_skill.py"))["package"]
    first = package(tmp_path)
    archive = first.read_bytes()
    assert package(tmp_path).read_bytes() == archive
    with ZipFile(first) as z:
        assert sorted(z.namelist()) == [
            "fundradar/LICENSE",
            "fundradar/SKILL.md",
            "fundradar/scripts/setup.mjs",
        ]
        assert z.read("fundradar/LICENSE") == (ROOT / "LICENSE").read_bytes().replace(
            b"\r\n", b"\n"
        )
        assert z.read("fundradar/SKILL.md") == (
            ROOT / "skills/fundradar/SKILL.md"
        ).read_bytes().replace(b"\r\n", b"\n")

    flat = package(tmp_path, flat=True)
    assert flat.read_bytes() == (ROOT / "downloads/FundRadar-skill.zip").read_bytes()
    with ZipFile(flat) as z:
        assert sorted(z.namelist()) == ["LICENSE", "SKILL.md", "scripts/setup.mjs"]
        assert z.read("scripts/setup.mjs") == (
            ROOT / "skills/fundradar/scripts/setup.mjs"
        ).read_bytes().replace(b"\r\n", b"\n")


def test_no_license_only_removal(tmp_path):
    license_file = tmp_path / ".cursor/skills/fundradar/LICENSE"
    license_file.parent.mkdir(parents=True)
    original = (ROOT / "LICENSE").read_bytes()
    license_file.write_bytes(original)
    installer.change("cursor", tmp_path, [], remove=True)
    assert license_file.read_bytes() == original


def test_edited_skill_blocks_removal_of_license(tmp_path):
    cfg, skill = installer.change("cursor", tmp_path, [])
    original = cfg.read_bytes()
    skill.write_bytes(b"custom")
    with pytest.raises(ValueError):
        installer.change("cursor", tmp_path, [], remove=True)
    assert cfg.read_bytes() == original
    assert skill.with_name("LICENSE").read_bytes() == (ROOT / "LICENSE").read_bytes()


def test_uninstall_failure_restores_entry(tmp_path, monkeypatch):
    cfg, skill = installer.change("cursor", tmp_path, [])
    files = [cfg, skill, skill.with_name("LICENSE")]
    before = [f.read_bytes() for f in files]
    write = installer.atomic_write

    def fail_license(path, data):
        if path.name == "LICENSE" and data is None:
            raise OSError
        write(path, data)

    monkeypatch.setattr(installer, "atomic_write", fail_license)
    with pytest.raises(OSError):
        installer.change("cursor", tmp_path, [], remove=True)
    assert [f.read_bytes() for f in files] == before
