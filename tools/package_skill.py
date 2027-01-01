"""Build the standalone Skill from an explicit allowlist, with its license."""

import tomllib
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def package(out, *, flat=False):
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    version = project["version"]
    source = ROOT / "skills/fundradar"
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    skill = (source / "SKILL.md").read_text(encoding="utf-8")
    header = skill.split("---", 2)[1].splitlines()
    if (
        license_text != (source / "LICENSE").read_text(encoding="utf-8")
        or f"license: {project['license']}" not in header
        or f"version: {version}-beta" not in header
    ):
        raise ValueError("Skill version or license mismatch")
    out.mkdir(parents=True, exist_ok=True)
    prefix = "" if flat else "fundradar/"
    suffix = "-root" if flat else ""
    target = out / f"FundRadar-skill{suffix}-{version}.zip"
    script = (source / "scripts/setup.mjs").read_text(encoding="utf-8")
    installer = (ROOT / "tools/install.py").read_text(encoding="utf-8")
    if (
        sha256(installer.encode()).hexdigest() not in script
        or f"v{version}-beta" not in script
    ):
        raise ValueError("Skill installer or version mismatch")
    with ZipFile(target, "w") as archive:
        for name, text in [
            ("SKILL.md", skill),
            ("LICENSE", license_text),
            ("scripts/setup.mjs", script),
        ]:
            entry = ZipInfo(prefix + name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, text.encode())
    return target


if __name__ == "__main__":
    for flat in (False, True):
        file = package(ROOT / "dist", flat=flat)
        print(sha256(file.read_bytes()).hexdigest(), file.name)
