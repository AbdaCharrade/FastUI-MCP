# 01 · MCP fundamentals

> The orders application in demo-dev keeps restarting. Can you find out why?

In K9s, a useful first step is to read the previous container’s logs. If a deployment just went out, you might also compare it with the preceding revision. In our first FastUI exercise, we asked Claude Desktop to make those two checks against a simulated incident.

Claude picked the right tools. Both calls failed.

The first requests used `orders`. Our server expected `demo-dev/orders`. We clicked **Allow once** for each request, and the server still rejected both. On the next attempt, Claude included the namespace and received the evidence.

That distinction is worth keeping in mind throughout the project. **The host can ask for permission to make a call. The server still decides whether it can accept the request.**

## What MCP does

The **Model Context Protocol (MCP)** gives applications a common way to discover what a server offers, describe the inputs an operation accepts and exchange requests and results. In FastUI, the same Python server works with two callers. Claude Desktop lets an engineer ask a question in everyday language. Our test client runs a predefined sequence of checks without using an AI model.

The easiest way to understand the [MCP architecture](https://modelcontextprotocol.io/docs/learn/architecture) is to follow one request across the process boundary.

```mermaid
flowchart LR
    Engineer["Engineer"] <-->|Question and report| Host
    subgraph Desktop["Claude Desktop"]
        Host["Host application"] <--> Client["MCP client"]
        Host <-->|Tool selection and interpretation| Model["Model interaction"]
    end
    Client <-->|JSON-RPC over stdio| Server["FastUI MCP server"]
    Server --> Pod["pod_evidence"]
    Server --> Diff["rollout_diff"]
    classDef person fill:#F1F5F9,stroke:#64748B,color:#0F172A
    classDef application fill:#E0E7FF,stroke:#4F46E5,color:#1E1B4B
    classDef service fill:#CCFBF1,stroke:#0F766E,color:#134E4A
    class Engineer person
    class Host,Client,Model application
    class Server,Pod,Diff service
    style Desktop fill:#F8FAFC,stroke:#94A3B8,color:#1E293B
```

- **Host** — Claude Desktop manages the conversation, presents approval requests and coordinates model interactions. The model can propose a tool call based on the question and available tool descriptions.
- **Client** — The MCP component inside the host handles communication with a particular server. A host can manage several clients, each connected to a different server.
- **Server** — The Python process started through [server.py](../server.py) registers a set of tools, validates arguments and runs the requested function. The [FastMCP implementation](../fastui_mcp/server.py) contains no model or incident diagnosis logic.

The diagram shows the configuration scenario. The local process boundary tells us where the tools run. It says nothing about where the host sends results for model processing. That distinction matters when deciding which data a tool may return.

## What a server can offer

The [MCP server specification](https://modelcontextprotocol.io/specification/2025-11-25/server) defines three ways to expose functionality and context. FastUI implements tools only.

| Capability | What the client can do | FastUI example |
|---|---|---|
| Tool | Call a named operation with arguments | Call `rollout_diff` to compare two revisions. |
| Resource | Read content identified by a URI | A future server could expose an incident runbook for the host to attach as context. |
| Prompt | Request a reusable message template, optionally with arguments | A future server could offer an investigation template with sections for evidence and open questions. |

A file on disk does not automatically become an MCP resource. For example, our infrastructure tools read [demo.json](../fastui_mcp/fixtures/demo.json) internally. The client can request a health summary or warning totals. It has no general-purpose file reader through this server.

## Following a tool call

The example below follows the [initialization sequence](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) for protocol revision `2025-11-25`, the version negotiated by the repository’s Python client and server during verification. The host can discover tools before an engineer asks a question.

```mermaid
sequenceDiagram
    participant C as MCP client
    participant S as FastUI server
    C->>S: initialize
    S-->>C: Protocol version and capabilities
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: Tool names, descriptions and schemas
    C->>S: tools/call · pod_evidence
    S-->>C: E1 · Previous container startup error
    C->>S: tools/call · rollout_diff
    S-->>C: E2 · Changes between revisions 41 and 42
```

During discovery, the client learns how to call each tool. For example, the current server declares the workload parameter as `Literal["demo-dev/orders"]`. FastMCP turns that annotation into a JSON schema with a required string whose only accepted value is `demo-dev/orders`.

Here is a simplified [tool call](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) as it travels over the connection. The client chooses the request ID so it can match the response to the request.

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "tools/call",
  "params": {
    "name": "pod_evidence",
    "arguments": {
      "workload": "demo-dev/orders"
    }
  }
}
```

The two successful calls give the engineer enough information to choose a next step.

| Evidence | Observation |
|---|---|
| E1 · 10:06 UTC | Revision 42 shows five restarts. The previous container exited with code 1 and reported that `DB_HOST` was missing. |
| E2 · 10:02 UTC | Revision 42 removed `DB_HOST`, added `DATABASE_HOST` and changed the container image. |

A configuration mismatch is a plausible explanation. **Which variable does the revision 42 image actually expect?** Checking that against the rendered deployment would help distinguish a manifest error from an image change. Neither tool establishes that revision 41 was healthy or that a rollback would restore service.

## Why the first two calls failed

The original tool accepted any string at the schema level. Our Python function then rejected the incomplete workload name. We made two changes, each addressing a different part of the problem.

1. We explained the required `<namespace>/<deployment>` format in the tool descriptions. In the next run Claude supplied the full identifier on both first attempts, reducing the observed calls from four to two.
2. We added the literal constraint. The SDK now rejects other strings before the function body runs. The [verification client](../tests/verify.py) checks this by submitting `prod/orders` and expecting a validation error.

One successful retry experiment gives us a useful example, not a general performance estimate. The schema also cannot decide whether a particular engineer is entitled to read a real workload. That decision requires an identity and an authorization policy.

We saw a similar issue with tool selection. With all four tools available, one report combined the orders crash with unrelated image pull warnings in `demo-shop`. The current server registers only the pair selected at startup. The verifier checks both discovery and direct attempts to call the excluded tools.

## How MCP fits alongside existing APIs

Consider a REST API that returns deployment history. A Python tool could call that API, compare two revisions and return only the changed variable names. The REST API would still own the deployment history. MCP would let different hosts discover and invoke the comparison through the same interface.

The [transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) determines how MCP messages travel.

| Transport | How it works | Implication for FastUI |
|---|---|---|
| Standard input/output (`stdio`) | The client starts a subprocess and exchanges JSON-RPC messages over its input and output streams. | Our current setup needs no listening port. Server diagnostics belong on standard error because standard output carries protocol messages. |
| Streamable HTTP | Clients send MCP messages to an HTTP endpoint. The server can stream responses when needed. | A possible shared deployment would need decisions about hosting, authentication and per-user access. This repository does not run an HTTP service. |

The [EKS collectors](../fastui_mcp/eks/) are separate command-line modules. They use the Kubernetes API directly. **The current MCP server serves synthetic evidence only** and refuses to start in live mode.

## Try it without Claude

After [installing the dependencies](../README.md#run-the-offline-exercise), run the verifier from the repository root.

```bash
python verify.py
```

Look for two discovery results. The configuration session exposes `pod_evidence` and `rollout_diff`. The infrastructure session exposes `get_pod_health` and `get_warning_events`. Each “unavailable as expected” line records a rejected call to a tool from the other scenario.

The verifier can tell you whether the right tools were exposed and whether the responses matched the fixture. Evaluating the quality of an incident report takes a separate check. Start by asking which observations support the proposed fix and what the engineer still needs to verify.
