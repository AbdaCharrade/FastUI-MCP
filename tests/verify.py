# Importing required modules
import asyncio
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pathlib import Path


# Test tool isolation.
async def verify_scenario(scenario):
    """
    Checking discovery and rejecting calls outside the selected scenario.

    :param scenario: Demo scenario to launch.
    :return: None
    """
    params = StdioServerParameters(
        command=sys.executable,
        env={"FASTUI_MODE": "demo", "FASTUI_SCENARIO": scenario},
        args=[str(Path(__file__).resolve().parents[1] / "server.py")],
    )

    async with stdio_client(params) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = await client.list_tools()

        for tool in tools.tools:
            print(f"Tool name: {tool.name}")
            print(f"Description: {tool.description}")
            print(f"Input Schema: {tool.inputSchema}")
            print("-" * 60)

        names = {t.name for t in tools.tools}
        allowed = {
            "configuration": {"pod_evidence", "rollout_diff"},
            "infrastructure": {"get_pod_health", "get_warning_events"},
        }
        assert names == allowed[scenario], (scenario, names)
        print(scenario, sorted(names))

        for name in sorted(set.union(*allowed.values()) - names):
            args = {"workload": "demo-dev/orders"} if name in allowed["configuration"] else {}
            blocked = await client.call_tool(name, args)
            assert blocked.isError and "Unknown tool" in blocked.content[0].text, blocked.content
            print(name, "unavailable as expected")

        if scenario == "configuration":
            await verify_configuration(client)
        else:
            await verify_infrastructure(client)


# Exercise the orders demo.
async def verify_configuration(client: ClientSession):
    """
    Testing valid requests and invalid workload identifiers.

    :param client: Initialized MCP session.
    :return: None
    """
    for name, expected in [
        ("pod_evidence", "DB_HOST missing"),
        ("rollout_diff", "removed ['DB_HOST']"),
    ]:
        result = await client.call_tool(name, {"workload": "demo-dev/orders"})
        assert not result.isError and expected in result.content[0].text
        print(result.content[0].text)

        denied = await client.call_tool(name, {"workload": "prod/orders"})
        assert denied.isError
        assert "type=literal_error" in denied.content[0].text
        print(name, "rejected prod/orders")


# Check the synthetic snapshot.
async def verify_infrastructure(client: ClientSession):
    """
    Validating structured health and warning responses.

    :param client: Initialized MCP session.
    :return: None
    """
    for name, key, expected in [
        ("get_pod_health", "not_ready_pods", 2),
        ("get_warning_events", "total_warning_records", 4),
    ]:
        result = await client.call_tool(name, {})

        assert not result.isError, result.content

        data = result.structuredContent

        assert data is not None
        assert data["source"] == "synthetic"
        assert data["namespace"] == "demo-shop"
        assert data[key] == expected

        print(name, "passed")


# Run both scenarios.
async def main():
    """
    Starting independent MCP sessions for both demos.

    :return: None
    """
    for scenario in ("configuration", "infrastructure"):
        await verify_scenario(scenario)


if __name__ == "__main__":
    asyncio.run(main())
