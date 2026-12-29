"""Read paired reports only, never use an arbitrary path supplied by the client."""

import re
from datetime import date
from pathlib import Path

from .models import Report

ID = re.compile(r"[0-9]{8}T[0-9]{6}-[a-f0-9]{32}")
PAGE = 10


def _validate(root, folder):
    runs = root / "runs"
    if (
        runs.is_symlink()
        or runs.resolve() != root.resolve() / "runs"
        or not ID.fullmatch(folder.name)
        or folder.resolve() != runs.resolve() / folder.name
    ):
        raise ValueError("日报目录无效")
    for name in ("report.json", "report.md"):
        p = folder / name
        if p.is_symlink() or not p.is_file() or p.stat().st_size > 16_000_000:
            raise ValueError("日报文件无效")


def _folders(root: Path):
    runs = root / "runs"
    if not runs.is_dir() or runs.is_symlink():
        return
    for folder in runs.iterdir():
        try:
            _validate(root, folder)
            yield folder
        except (ValueError, OSError, RuntimeError):
            continue


def read(root, identifier, *, historical=True):
    if not isinstance(identifier, str) or not ID.fullmatch(identifier):
        raise ValueError("日报编号无效")
    folder = root / "runs" / identifier
    _validate(root, folder)
    report = Report.model_validate_json((folder / "report.json").read_bytes())
    return {
        "id": identifier,
        "historical": historical,
        "report": report.model_dump(mode="json"),
        "markdown": (folder / "report.md").read_text(encoding="utf-8"),
    }


def latest(root):
    for folder in sorted(
        _folders(root),
        key=lambda f: ((f / "report.json").stat().st_mtime_ns, f.name),
        reverse=True,
    ):
        try:
            return read(root, folder.name, historical=False)
        except (OSError, ValueError):
            continue
    return {}


def listing(root, day="", page=1):
    if type(page) is not int or page < 1 or not isinstance(day, str):
        raise ValueError("分页无效")
    prefix = date.fromisoformat(day).strftime("%Y%m%d") if day else ""
    folders = sorted(
        (f for f in _folders(root) if f.name.startswith(prefix)),
        key=lambda f: (f.name[:15], (f / "report.json").stat().st_mtime_ns, f.name),
        reverse=True,
    )
    items = []
    for folder in folders[(page - 1) * PAGE : page * PAGE]:
        try:
            report = Report.model_validate_json((folder / "report.json").read_bytes())
            items.append(
                {
                    "id": folder.name,
                    "as_of": report.as_of.isoformat(),
                    "hours": report.hours,
                    "count": len(report.events),
                    "pdf": sum(e.pdf_text for e in report.events),
                    "demo": report.mode == "demo",
                    "partial": bool(
                        report.uncovered
                        or report.missing_funds
                        or any("failure" in s for s in report.source_status.values())
                        or any("持仓同步失败" in w for w in report.warnings)
                    ),
                }
            )
        except (OSError, ValueError):
            items.append({"id": folder.name, "damaged": True})
    return {
        "total": len(folders),
        "page": page,
        "more": page * PAGE < len(folders),
        "items": items,
    }
