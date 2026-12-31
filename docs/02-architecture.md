# 02 · Architecture

[01 · MCP fundamentals](01-mcp-fundamentals.md) · [Repository overview](../README.md)

If the DEV cluster disappears tomorrow, what happens to the FastUI demo?

The demo still works. Claude Desktop can investigate the same five pods, read the same warnings and draft an incident ticket. The only part that loses its data source is the set of commands an engineer runs against EKS.

That separation was a deliberate choice. With the planned migration from EKS to ECS, we wanted colleagues to be able to repeat the investigation after the original cluster had been retired. We also needed a way to test the agent without sending live infrastructure data to it.

## Two ways to run FastUI

The repository has two entry points for investigating workloads. They share configuration code and use similar names for their results, but they run in separate processes and read from different sources.

```mermaid
flowchart TB
    subgraph Demo["Synthetic investigation"]
        direction LR
        Host["Claude Desktop"] <-->|stdio| Server["FastUI MCP server"]
        Test["Verification client"] <-->|stdio| Server
        Server -->|Reads| Data["Selected scenario"]
    end
    subgraph Live["Live diagnostics"]
        direction LR
        Engineer["Engineer"] -->|Runs| CLI["Python collector"]
        CLI <-->|Pod or event list| API["Kubernetes API"]
        CLI -->|Prints| Report["Local JSON summary"]
    end
    classDef caller fill:#E0E7FF,stroke:#4F46E5,color:#1E1B4B
    classDef demo fill:#CCFBF1,stroke:#0F766E,color:#134E4A
    classDef live fill:#FEF3C7,stroke:#B45309,color:#78350F
    class Host,Test,Engineer caller
    class Server,Data demo
    class CLI,API,Report live
    style Demo fill:#F0FDFA,stroke:#0F766E,color:#134E4A
    style Live fill:#FFFBEB,stroke:#B45309,color:#78350F
```

Each caller on the demo side starts its own server process. Running [verify.py](../verify.py) in a terminal does not connect to the process Claude Desktop is using. This is why a successful test run can leave the tools in an open Claude session unchanged.

On the live side, an engineer selects a collector from the terminal. The collector prints its result and exits. **There is no route from an MCP tool to the live collectors.** Setting `FASTUI_MODE=live` causes the MCP server to refuse startup.

## What happens at startup

The root [server.py](../server.py) is deliberately small. It gives desktop clients a stable launch path while the implementation lives in [fastui_mcp/server.py](../fastui_mcp/server.py).

1. [config.py](../fastui_mcp/config.py) locates `.config/.env` relative to the repository. Variables already set in the process take precedence. With neither source configured, FastUI selects `demo` and `infrastructure`.
2. Configuration validation rejects unknown values. Live mode also requires the infrastructure scenario and all six connection settings listed in the [configuration template](../.config/.env.example).
3. The MCP module checks the mode, looks up the selected pair of Python functions in `tools_by_scenario` and registers them with FastMCP.
4. The launcher starts the stdio transport. The client can now discover the registered tools.

| Mode | Scenario | Available operations | Data source |
|---|---|---|---|
| `demo` | `configuration` | `pod_evidence`, `rollout_diff` | Synthetic startup error and revision comparison for `demo-dev/orders` |
| `demo` | `infrastructure` | `get_pod_health`, `get_warning_events` | Fixed [demo-shop snapshot](../fastui_mcp/fixtures/demo.json) |
| `live` | `infrastructure` | Standalone health and event commands only | Configured Kubernetes namespace |

Mode and scenario are chosen at startup. Neither is a tool argument. To switch demos, change the scenario in the environment used by the host and restart its server process.

### Why register only two tools?

An early version exposed all four tools. We asked about image pull failures in `demo-shop` and received a Jira draft that also discussed a missing database variable in `demo-dev/orders`. Claude noticed the namespace mismatch and still combined the incidents.

A more precise prompt helped in the next run. We then moved the decision into the server. In the infrastructure scenario, even a direct request for `rollout_diff` returns an unknown-tool error. This gives us a property we can test independently of how someone phrases a question.

## Following a warning from the snapshot to the report

Consider the question “Why are there four warnings if only three resources are affected?” The infrastructure scenario can answer it without a cluster connection.

```mermaid
sequenceDiagram
    participant H as Host and MCP client
    participant S as FastUI server
    participant F as demo.json
    H->>S: Call get_warning_events with no arguments
    S->>F: Read the snapshot
    F-->>S: Namespace, timestamp, health and warnings
    S->>S: Select warnings and label the source synthetic
    S-->>H: Structured warning summary
    H->>H: Compare records with distinct resources
```

The internal helper `demo_report("warnings")` returns the warning section together with the namespace, timestamp and source. The client never supplies a file path. The companion health tool uses the same helper to read the health section.

| What we count | Snapshot result | Interpretation |
|---|---:|---|
| Warning records | 4 | Three pod records and one autoscaler record |
| Distinct resources | 3 | Two pods and one HorizontalPodAutoscaler (HPA) |
| Reported occurrences | 49 | 42 for `Failed` and 7 for `FailedGetResourceMetric` |

A single resource can appear in more than one warning record. The summary preserves enough detail to explain the totals, but it drops the identifiers needed to link a particular warning to a particular pod. Likewise, the health summary counts waiting **containers** and pending **pods** separately. Matching totals alone cannot establish a one-to-one relationship.

This matters when drafting a ticket. “Image pull failures and missing HPA metrics were observed together” is supported by the snapshot. “The image failures caused the metrics gap” needs more evidence. The host can draft either sentence, and the engineer reviewing the report has to tell them apart. FastUI has no Jira write tool.

## How the live collectors work

The live commands share a [connection module](../fastui_mcp/eks/connection.py). It checks that live mode is enabled, opens the configured kubeconfig and looks up the selected context. It compares the region and cluster name in the referenced EKS ARN with the expected settings before creating the Kubernetes client.

```mermaid
sequenceDiagram
    actor E as Engineer
    participant C as Local collector
    participant K as Kubernetes Python client
    participant A as AWS CLI
    participant P as Kubernetes API
    E->>C: Run health or events in live mode
    C->>C: Validate settings and context
    C->>K: Load the selected kubeconfig context
    K->>A: Run the configured EKS credential command
    A-->>K: Return token using the active AWS session
    K->>P: Request pods or warning events in one namespace
    P-->>K: Return authorized results
    K-->>C: Kubernetes objects
    C->>C: Aggregate locally
    C-->>E: Print JSON summary
```

This sequence describes the AWS SSO setup used in the DEV exercise. The kubeconfig determines the credential command. The collector does not independently verify the AWS account, the identity selected by that command or the cluster endpoint. Use a trusted kubeconfig and verify the target before running a live command.

| Module | What it reads | What leaves the collector |
|---|---|---|
| [health.py](../fastui_mcp/eks/health.py) | Pod phases, Ready conditions and regular container states | Readiness totals, phases and waiting reasons |
| [events.py](../fastui_mcp/eks/events.py) | Warning records, resource UIDs, reasons, messages and counters | Record totals, distinct-resource counts, reasons, categories and occurrences |
| [classifier.py](../fastui_mcp/eks/classifier.py) | One event message at a time | A predefined category such as `IMAGE_NOT_FOUND`, `UNKNOWN` or `UNCLASSIFIED` |

The event collector uses a set of UIDs to count each identified resource once. A record without a UID contributes to the record total but cannot contribute to that distinct count. For occurrences, the collector prefers the event series count, then the event count, and falls back to one. The timestamp marks collection time. It does not define a reporting window.

The collectors omit raw event messages and resource names from their summaries. Namespace names, reasons and aggregate counts remain visible. Neither collector reads application logs or node logs. The code only issues read requests, but the AWS identity can have broader permissions. Running a collector does not reduce those permissions.

## Verifying the boundaries

From the repository root, with the [development environment](../README.md#run-the-offline-exercise) active, run these two checks.

```bash
python verify.py
python -m unittest discover -s tests
```

The [MCP verification client](../tests/verify.py) explicitly starts both demo scenarios, checks their tool lists and calls the excluded tools to confirm rejection. It also checks the workload restriction and fixture responses. The [collector tests](../tests/test_collectors.py) use simulated Kubernetes objects to exercise the demo guard, repeated warnings and multiple waiting containers on one pod.

Both checks run without AWS credentials. They establish what the local code exposes and how it counts evidence. A live connection test and an assessment of an agent’s diagnosis answer different questions.
