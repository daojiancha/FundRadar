import json
import shutil
import sys
from pathlib import Path

import pytest

from fundradar.cli import main
from fundradar.pipeline import demo
from fundradar.report import render

DEMO = Path(__file__).resolve().parents[1] / "examples/demo"


def run_cli(monkeypatch, root, *args):
    monkeypatch.setattr(
        sys, "argv", ["fundradar", "demo", "--out", str(root), *map(str, args)]
    )
    return main()


def test_demo_without_network(tmp_path, monkeypatch):
    for key in ["OPENAI_API_KEY", "FUNDRADAR_OLLAMA_KEY", "FUNDRADAR_FEISHU_URL"]:
        monkeypatch.delenv(key, raising=False)
    for _ in range(2):
        assert run_cli(monkeypatch, tmp_path) == 0
    reports = list(tmp_path.glob("runs/*/report.json"))
    assert len(reports) == 2 and reports[0].read_bytes() == reports[1].read_bytes()
    data = json.loads(reports[0].read_text())
    events = data["events"]
    projection = {
        "as_of": data["as_of"],
        "hours": data["hours"],
        **data["counts"],
        "ordered_ids": [e["id"] for e in events],
        "direct": [e["id"] for e in events if e["direct"]],
        "funds_by_event": {
            e["id"]: [h["fund_id"] for h in e["holdings"]] for e in events
        },
        "overlap": data["overlap"],
        "title_only": [e["id"] for e in events if e["mode"] == "title_only"],
    }
    assert projection == json.loads((DEMO / "expected.json").read_text())
    assert all("body" not in e and e["origins"] for e in events)
    assert data["schema_version"] == 1 and not data["missing_funds"]
    md = reports[0].with_suffix(".md").read_text()
    for word in [
        "8.00%",
        "6.00%",
        "仅标题",
        "更正",
        "100万元至120万元",
        "2026-07-15",
        "2026-06-30",
        "同公司",
    ]:
        assert word in md
    assert "14.00%" not in md and "SH.600003" not in md


@pytest.fixture
def custom(tmp_path):
    folder = tmp_path / "case"
    shutil.copytree(DEMO, folder)
    (folder / "expected.json").unlink()
    return folder


def test_unsafe_text(custom):
    item = json.loads((custom / "notices.jsonl").read_text().splitlines()[0])
    item.update(
        title="![](https://evil.org)\n# <img src=x>|",
        body="<script>test</script> 1。",
        url="https://example.org/a)![x](https://evil.org",
    )
    (custom / "notices.jsonl").write_text(json.dumps(item))
    md = render(demo(custom / "config.json"))
    assert (
        "![" not in md
        and "<script>" not in md
        and "<img" not in md
        and "\n# <" not in md
    )
    assert "%29" in md


@pytest.mark.parametrize(
    "change",
    [
        {"ai": {"enabled": True}},
        {"feishu": {"enabled": True}},
        {"sources": [{"kind": "cninfo"}]},
    ],
)
def test_demo_refuses_external(custom, monkeypatch, change):
    path = custom / "config.json"
    path.write_text(json.dumps(json.loads(path.read_text()) | change))
    assert run_cli(monkeypatch, custom, "--config", path) == 1
    assert not (custom / "runs").exists()


def test_no_snapshot_is_not_empty(custom, monkeypatch):
    path = custom / "config.json"
    cfg = json.loads(path.read_text())
    cfg["watch"] = {"funds": ["F.999999"]}
    path.write_text(json.dumps(cfg))
    assert run_cli(monkeypatch, custom, "--config", path) == 2
    md = next(custom.glob("runs/*/report.md")).read_text()
    assert "缺少" in md and "未发现相关公告" not in md


def test_empty(custom):
    (custom / "notices.jsonl").write_text("")
    assert "已接入来源中未发现相关公告" in render(demo(custom / "config.json"))


def test_overlap_keeps_evidence_without_news(custom):
    (custom / "notices.jsonl").write_text("")
    report = demo(custom / "config.json")
    md = render(report)
    assert (
        "2026-06-30" in md and "2026-07-18" in md and "https://example.org/f22/q2" in md
    )
    assert "https://example.org/f22/q2" in report.model_dump_json()


def test_invalid_notice_does_not_leak_secrets(custom, monkeypatch, capsys):
    item = json.loads((custom / "notices.jsonl").read_text().splitlines()[0])
    item["url"] = "https://x:private-secret@example.org/doc"
    (custom / "notices.jsonl").write_text(json.dumps(item))
    assert run_cli(monkeypatch, custom, "--config", custom / "config.json") == 1
    err = capsys.readouterr().err
    assert "行 1" in err and "private-secret" not in err


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("预计增加1亿元\n至2亿元。", "预计增加1亿元\n至2亿元。"),
        ("预计增加1亿元至", None),
        ("公司公告。预计增加1亿元至", "公司公告。"),
    ],
)
def test_excerpt_complete_sentence(custom, body, expected):
    item = json.loads((custom / "notices.jsonl").read_text().splitlines()[0])
    item["body"] = body
    (custom / "notices.jsonl").write_text(json.dumps(item))
    assert demo(custom / "config.json").events[0].excerpt == expected
