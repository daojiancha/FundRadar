import asyncio
import json
import tomllib

import pytest

from fundradar import agent, installer
from fundradar.report import save


def call(name, **kwargs):
    return asyncio.run(agent.Radar().query(name, **kwargs))


def test_offline_link_and_evidence():
    result = call("get_fund_announcements", fund_code="000022")
    assert result["fictional"] and result["total"] == 1
    item = result["items"][0]
    assert item["stock_id"] == "SZ.000002"
    assert [row["weight_pct"] for row in item["holdings"]] == ["8.00", "6.00"]
    assert "body" not in item and item["url"].startswith("https://")
    evidence = call("get_announcement_evidence", event_id=item["event_id"])
    assert evidence["items"][0]["mode"] == "title_only"
    assert not evidence["items"][0]["excerpt"]
    assert call("get_stock_announcements", stock_code="600001")["total"] == 2
    assert call("get_fund_holdings", fund_code="000011")["total"] == 2
    assert call("get_daily_report", limit=1)["truncated"]
    assert call("get_source_status")["source_status"] == {"jsonl": "success"}
    assert not call("get_fund_announcements", fund_code="999999")["items"]


@pytest.mark.parametrize(
    "args",
    [
        {"fund_code": "../foo"},
        {"fund_code": "１２３４５６"},
        {"fund_code": 22},
        {"fund_code": "000022", "limit": 21},
        {"fund_code": "000022", "url": "https://example.org"},
    ],
)
def test_bad_arguments(args):
    with pytest.raises(ValueError):
        call("get_fund_announcements", **args)


def test_saved_report_restricts_disclosure(tmp_path):
    radar = agent.Radar(root=tmp_path)
    with pytest.raises(ValueError):
        asyncio.run(radar.query("get_source_status"))
    save(agent.demo(agent.bundled_config()), tmp_path)
    data = asyncio.run(radar.query("get_fund_holdings", fund_code="000022"))
    assert data["mode"] == "local" and data["fictional"]
    assert data["holdings_scope"] == "report_evidence_only"
    assert str(tmp_path) not in json.dumps(data)


def test_codex_roundtrip(tmp_path):
    cfg = tmp_path / ".codex/config.toml"
    cfg.parent.mkdir()
    original = b"# settings\n[features]\nother = true\n"
    cfg.write_bytes(original)
    installer.change("codex", tmp_path, [], dry_run=True)
    assert cfg.read_bytes() == original
    for _ in range(2):
        installer.change("codex", tmp_path, [])
    parsed = tomllib.loads(cfg.read_text())
    assert parsed["features"]["other"]
    assert parsed["mcp_servers"]["fundradar"]["args"] == ["-I", "-m", "fundradar.agent"]
    installer.change("codex", tmp_path, [], remove=True)
    assert cfg.read_bytes() == original


def test_config_conflict(tmp_path):
    cfg = tmp_path / ".cursor/mcp.json"
    cfg.parent.mkdir()
    original = b'{"mcpServers":{"fundradar":{"command":"other"}}}'
    cfg.write_bytes(original)
    for remove in (True, False):
        with pytest.raises(ValueError):
            installer.change("cursor", tmp_path, [], remove=remove)
        assert cfg.read_bytes() == original


def test_install_rollback(tmp_path, monkeypatch):
    cfg = tmp_path / ".cursor/mcp.json"
    cfg.parent.mkdir()
    cfg.write_text('{"other": true}')
    write = installer.atomic_write

    def fail_skill(path, content):
        if path.name == "SKILL.md":
            raise OSError
        write(path, content)

    monkeypatch.setattr(installer, "atomic_write", fail_skill)
    with pytest.raises(OSError):
        installer.change("cursor", tmp_path, [])
    assert cfg.read_text() == '{"other": true}'


@pytest.mark.parametrize("client", ["cursor", "workbuddy", "claude", "vscode"])
def test_json_roundtrip(tmp_path, client):
    path, _skills, key = installer.CLIENTS[client]
    cfg = tmp_path / path
    cfg.parent.mkdir(exist_ok=True)
    original = {key: {"other": {"command": "keep"}}, "other": True}
    cfg.write_text(json.dumps(original))
    options = ["--local", str(tmp_path / "演示 目录")]
    for _ in range(2):
        _, skill = installer.change(client, tmp_path, options)
    assert skill.read_bytes() == installer.skill_bytes()
    assert json.loads(cfg.read_bytes())[key]["fundradar"]["args"][-1] == options[-1]
    installer.change(client, tmp_path, options, remove=True)
    assert json.loads(cfg.read_bytes()) == original and not skill.exists()


def test_live_snapshot_is_bounded_and_reused(monkeypatch):
    from fundradar.models import Batch

    calls = []

    async def fake(stock, since, until, client):
        calls.append(stock)
        return Batch(source="sse:" + stock, coverage={stock}, status="failure")

    monkeypatch.setattr("fundradar.sources.fetch_sse", fake)
    radar = agent.Radar(live=agent.Settings(stocks=["SH.601998"]))
    for _ in range(2):
        data = asyncio.run(radar.query("get_source_status"))
        assert data["partial"] and not data["fictional"] and data["mode"] == "live"
    assert calls == ["SH.601998"]


def test_expired_budget_keeps_misses_explicit(tmp_path):
    r, _index, code = asyncio.run(
        agent.collect_snapshot(
            agent.Settings(stocks=["SH.601998"]).config(),
            [],
            None,
            24,
            tmp_path,
            deadline=0,
        )
    )
    assert code and r.uncovered == ["SH.601998"] and not r.events


def test_read_failure_never_leaks_exception(monkeypatch):
    async def broken(*a, **kw):
        raise OSError("sensitive/token")

    monkeypatch.setattr(agent, "collect_snapshot", broken)
    with pytest.raises(ValueError) as err:
        asyncio.run(agent.Radar(live=agent.Settings()).query("get_source_status"))
    assert "sensitive" not in str(err.value)


def test_menu_and_custom_codex_home(tmp_path, monkeypatch):
    import sys

    home = tmp_path / "custom"
    monkeypatch.setenv("CODEX_HOME", str(home))
    monkeypatch.setattr(sys, "argv", ["fundradar-agent", "menu"])
    answers = iter(["1", "3", "000333"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    installer.main()
    entry = tomllib.loads((home / "config.toml").read_text())["mcp_servers"][
        "fundradar"
    ]
    assert entry["args"][-2:] == ["--stock", "SZ.000333"]
    assert "HTTPS_PROXY" in entry["env_vars"]


def test_symlink_outside_project_is_rejected(tmp_path):
    external = tmp_path / "other"
    external.mkdir()
    project = tmp_path / "project"
    project.mkdir()
    try:
        (project / ".cursor").symlink_to(external, target_is_directory=True)
    except OSError:
        pytest.skip("Symlink permission unavailable")
    with pytest.raises(ValueError):
        installer.change("cursor", project, [])
    assert not list(external.iterdir())


def test_workbuddy_stores_explicit_transport(tmp_path):
    cfg, skill = installer.change("workbuddy", tmp_path, [])
    data = json.loads(cfg.read_bytes())
    assert data["mcpServers"]["fundradar"]["type"] == "stdio"
    data["disabledMcpServers"] = ["other"]
    cfg.write_text(json.dumps(data))
    installer.change("workbuddy", tmp_path, [])
    installer.change("workbuddy", tmp_path, [], remove=True)
    assert json.loads(cfg.read_bytes()) == {
        "mcpServers": {},
        "disabledMcpServers": ["other"],
    }
    assert not skill.exists()


@pytest.mark.parametrize("transport", [True, False])
@pytest.mark.parametrize("old_tag", ["v0.5.0-beta", "v0.5.1-beta", "v0.6.0-beta"])
def test_workbuddy_tagged_upgrade(tmp_path, monkeypatch, transport, old_tag):
    import hashlib

    opts = ["--on-demand", "--hours", "168"]

    def runtime(v):
        return str(
            tmp_path / ".fundradar" / "agents" / v / "runtime" / "bin" / "python"
        )

    monkeypatch.setattr(installer.sys, "executable", runtime(old_tag))
    cfg, skill = installer.change("workbuddy", tmp_path, opts)
    prior = ("fixture " + old_tag).encode()
    monkeypatch.setitem(
        installer.LEGACY_WORKBUDDY, hashlib.sha256(prior).hexdigest(), old_tag
    )
    skill.write_bytes(prior)
    skill.with_name("LICENSE").unlink()
    data = json.loads(cfg.read_bytes())
    entry = data["mcpServers"]["fundradar"]
    if transport:
        entry["type"] = "stdio"
    else:
        entry.pop("type", None)
    data["disabledMcpServers"] = []
    cfg.write_text(json.dumps(data))
    monkeypatch.setattr(installer.sys, "executable", runtime("v0.7.0-beta"))
    with pytest.raises(ValueError):
        installer.change("workbuddy", tmp_path, [])
    installer.change("workbuddy", tmp_path, opts)
    assert json.loads(cfg.read_bytes())["mcpServers"]["fundradar"][
        "command"
    ] == runtime("v0.7.0-beta")
    installer.change("workbuddy", tmp_path, opts, remove=True)
    assert not skill.exists()


@pytest.mark.parametrize(
    "field,value",
    [
        ("type", "http"),
        ("command", "custom"),
        ("args", ["custom"]),
        ("env", {"test": "test"}),
    ],
)
def test_workbuddy_preserves_user_edits(tmp_path, field, value):
    cfg, skill = installer.change("workbuddy", tmp_path, [])
    data = json.loads(cfg.read_bytes())
    data["mcpServers"]["fundradar"][field] = value
    cfg.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        installer.change("workbuddy", tmp_path, [], remove=True)
    assert skill.exists() and json.loads(cfg.read_bytes()) == data
