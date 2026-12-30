"""Exercise the installed application over real stdio, using only fictional data."""

import asyncio
import json
import tempfile
import tomllib
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from fundradar.agent import TOOLS
from fundradar.installer import CLIENTS, change


async def check():
    with tempfile.TemporaryDirectory(prefix="FundRadar 测试 ") as tmp:
        for name, (_, _, key) in CLIENTS.items():
            base = Path(tmp) / name
            cfg, skill = change(name, base, [])
            data = (tomllib.loads if name == "codex" else json.loads)(
                cfg.read_text(encoding="utf-8")
            )
            license_file = skill.with_name("LICENSE")
            assert "NO CLAUDE EXCLUSION" in license_file.read_text(encoding="utf-8")
            assert all(tool in skill.read_text(encoding="utf-8") for tool in TOOLS)
            for part in key.split("."):
                data = data[part]
            entry = data["fundradar"]
            server = StdioServerParameters(
                command=entry["command"], args=entry["args"], cwd=tmp
            )
            async with (
                stdio_client(server) as (read, write),
                ClientSession(read, write) as session,
            ):
                await session.initialize()
                tools = (await session.list_tools()).tools
                assert {t.name for t in tools} == set(TOOLS)
                assert all(
                    t.annotations.readOnlyHint and not t.annotations.openWorldHint
                    for t in tools
                )

                async def invoke(tool, **params):
                    response = await session.call_tool(tool, params)
                    assert not response.isError, response.content
                    result = response.structuredContent
                    assert (
                        result["fictional"]
                        and json.loads(response.content[0].text) == result
                    )
                    return result

                assert (
                    await invoke("ask_fundradar", question="基金 000022 持仓股公告")
                )["total"] == 1
                assert (await invoke("search_securities", keyword="乙公司"))[
                    "status"
                ] == "matched"
                assert (await invoke("get_new_announcements"))["total"] == 3
                assert (await invoke("get_fund_changes", fund_code="000011"))["counts"][
                    "retained"
                ] == 1
                comparison = await invoke(
                    "compare_fund_holdings", fund_codes=["000011", "000022"]
                )
                assert comparison["pairs"][0]["overlap_weight_pct"] == "6.00"
                assert not (await invoke("get_source_status"))["partial"]
                assert (await invoke("get_daily_report"))["total"] == 3
                assert (await invoke("get_stock_announcements", stock_code="600001"))[
                    "total"
                ] == 2
                assert (await invoke("get_fund_holdings", fund_code="000022"))[
                    "total"
                ] == 1
                linked = await invoke("get_fund_announcements", fund_code="000022")
                assert linked["total"] == 1
                row = linked["items"][0]
                assert [h["weight_pct"] for h in row["holdings"]] == ["8.00", "6.00"]
                evidence = await invoke(
                    "get_announcement_evidence", event_id=row["event_id"]
                )
                assert evidence["items"][0]["url"] == row["url"]
                assert (
                    await session.call_tool(
                        "get_daily_report", {"path": "../config.json"}
                    )
                ).isError
            change(name, base, [], remove=True)
            assert not skill.exists() and not license_file.exists()
            print(name, "OK - stdio x 11, invalid input rejected, uninstall")


async def main():
    async with asyncio.timeout(120):
        await check()


if __name__ == "__main__":
    asyncio.run(main())
