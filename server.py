# Importing required packages
from mcp.server.fastmcp import FastMCP
from typing import Literal

server = FastMCP(name="FastUI Training")


def check(workload: str):
    """

    :param workload:
    :return:
    """
    if workload != "demo-dev/orders":
        raise ValueError("Outside demo scope")


@server.tool()
def pod_evidence(workload: Literal["demo-dev/orders"]) -> str:
    """
    Retrieve synthetic Kubernetes pod status, restart count,
    exit code and previous container startup error.

    Use this tool when investigating application crashes
    or unexpected container restarts.

    Args:
        workload: Workload identifier in the exact format
                '<namespace>/<deployment>'.
                The only supported workload is 'demo-dev/orders'.
                Never provide the deployment name alone.
    Returns:
        Pod status and diagnostic evidence.
    """

    check(workload=workload)
    return "E1 | 10:06 UTC | revision 42 | CrashLoopBackOff | 5 restarts | previous exit 1 | startup: required variable DB_HOST missing"


@server.tool()
def rollout_diff(workload: Literal["demo-dev/orders"]) -> str:
    """
    Compare two consecutive synthetic Kubernetes deployment
    revisions and identify configuration changes.

    Use this tool when investigating whether a recent
    deployment introduced an application failure.

    Args:
        workload: Workload identifier in the exact format
            '<namespace>/<deployment>'.
            The only supported workload is 'demo-dev/orders'.
            Never provide the deployment name alone.

    Returns:
        Deployment revision differences and configuration changes.
    """

    check(workload=workload)
    before, after = {"DB_HOST", "PORT"}, {"DATABASE_HOST", "PORT"}
    return (
        f"E2 | 10:02 UTC | revision 41 -> 42 "
        f"| removed {sorted(before - after)} "
        f"| added {sorted(after - before)} "
        f"| image also changed"
    )


if __name__ == "__main__":
    server.run(transport="stdio")
