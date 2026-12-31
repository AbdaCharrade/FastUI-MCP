# Importing required modules
import json
from fastui_mcp.config import FASTUI_MODE, FASTUI_SCENARIO
from mcp.server.fastmcp import FastMCP
from pathlib import Path
from typing import Literal

server = FastMCP(name="FastUI Training")


# Limit the demo to one workload.
def check(workload: str):
    """
    Validating the workload identifier.

    :param workload: Exact namespace/deployment pair.
    :return: None
    """
    if workload != "demo-dev/orders":
        raise ValueError("Outside demo scope")


# Read the previous startup error.
def pod_evidence(workload: Literal["demo-dev/orders"]) -> str:
    """
    Retrieving synthetic crash evidence for demo-dev/orders.

    :param workload: Use demo-dev/orders, including the namespace.
    :return: Restart count, exit code and startup error.
    """

    check(workload=workload)
    return "E1 | 10:06 UTC | revision 42 | CrashLoopBackOff | 5 restarts | previous exit 1 | startup: required variable DB_HOST missing"


# Compare revisions 41 and 42.
def rollout_diff(workload: Literal["demo-dev/orders"]) -> str:
    """
    Comparing synthetic rollout settings for demo-dev/orders.

    :param workload: Use demo-dev/orders, including the namespace.
    :return: Changed variable names and image status.
    """

    check(workload=workload)
    before, after = {"DB_HOST", "PORT"}, {"DATABASE_HOST", "PORT"}
    return (
        f"E2 | 10:02 UTC | revision 41 -> 42 "
        f"| removed {sorted(before - after)} "
        f"| added {sorted(after - before)} "
        f"| image also changed"
    )


# Read one fixture section.
def demo_report(section: str) -> dict:
    """
    Loading a snapshot with its source and timestamp.

    :param section: Either health or warnings.
    :return: Labeled demo data.
    """

    demo_file = Path(__file__).parent / "fixtures" / "demo.json"
    data = json.loads(demo_file.read_text(encoding="utf-8"))

    return {
        "source": "synthetic",
        "namespace": data["namespace"],
        "timestamp": data["timestamp"],
        **data[section],
    }


# Report pod readiness.
def get_pod_health() -> dict[str, object]:
    """
    Summarizing synthetic demo-shop pod and container health.

    :return: Pod phases, readiness totals and container waiting reasons.
    """

    return demo_report("health")


# Report warning totals.
def get_warning_events() -> dict[str, object]:
    """
    Grouping synthetic demo-shop warnings by kind and reason.

    :return: Records, distinct resources and cumulative occurrences.
    """

    return demo_report("warnings")


# Prevent live MCP access until explicitly implemented
if FASTUI_MODE != "demo":
    raise RuntimeError("Live MCP access is disabled")


# Define available tools for each simulation scenario
tools_by_scenario = {
    "configuration": (pod_evidence, rollout_diff),
    "infrastructure": (get_pod_health, get_warning_events),
}


# Register only the selected scenario's tools
for tool in tools_by_scenario[FASTUI_SCENARIO]:
    server.add_tool(tool)
