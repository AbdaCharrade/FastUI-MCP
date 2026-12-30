# Importing required modules
import asyncio
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name("server.py"))])

    async with stdio_client(params) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = await client.list_tools()

        for tool in tools.tools:
            print(f"Tool name: {tool.name}")
            print(f"Description: {tool.description}")
            print(f"Input Schema: {tool.inputSchema}")
            print("-" * 60)

        names = {t.name for t in (await client.list_tools()).tools}
        assert names == {"pod_evidence", "rollout_diff"}
        print("Discovered", sorted(names))

        for name, expected in [
            ("pod_evidence", "DB_HOST missing"),
            ("rollout_diff", "removed ['DB_HOST']")
        ]:
            result = await client.call_tool(name, {"workload": "demo-dev/orders"})
            assert not result.isError and expected in result.content[0].text
            print(result.content[0].text)

            denied = await client.call_tool(name, {"workload": "prod/orders"})
            assert denied.isError
            assert "type=literal_error" in denied.content[0].text
            print(name, "rejected prod/orders")


asyncio.run(main())
