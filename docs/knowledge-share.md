# FastUI Knowledge Share | Why is the orders pod restarting?

**Working draft for [FastUI Knowledge Share](https://mhp.atlassian.net/wiki/x/CQAaRw)** · Local proof of concept · Synthetic data

An engineer sees CrashLoopBackOff in K9s after a rollout. Can an agent collect enough evidence to suggest a useful next check before someone asks for a rollback?

## 1. Start with the investigation

In K9s, identify the affected workload and revision. Read the previous container’s startup error. Compare the current deployment with the last working revision. Write down what changed, what remains uncertain and who should check it.

The repetitive work is collecting and comparing evidence. The decision to change a deployment stays with the engineer. For this exercise, a single script could collect the same evidence. MCP earns its place if several approved clients can reuse the tools or an agent can choose the right follow-up based on the first result.

## 2. Where MCP fits

The host is the application the engineer uses. Its agent interprets the question. An MCP client inside the host discovers tools and calls them using a shared protocol. The server implements those tools and determines what data they can return. The model can reason over the results. It can also misinterpret them, so the answer should cite the observations.

```mermaid
sequenceDiagram
    actor E as Engineer
    participant H as Host and agent
    participant C as MCP client
    participant S as FastUI MCP server
    participant D as Synthetic data
    E->>H: Why is demo-dev/orders restarting?
    H->>C: Discover available tools
    C->>S: tools/list
    S-->>C: Names, descriptions and schemas
    C-->>H: Available tools
    loop For each selected tool
        H->>C: Tool name and workload
        C->>S: tools/call
        S->>S: Check workload scope
        S->>D: Read allowed evidence
        D-->>S: Observation
        S-->>C: Tool result
        C-->>H: Evidence with source ID
    end
    H-->>E: Hypothesis, evidence and next check
```

The diagram shows the proposed agent interaction. The automated test drives the client directly. The local server communicates over standard input and output. A shared service would need a hosting and identity design of its own. See the [MCP architecture overview](https://modelcontextprotocol.io/docs/learn/architecture) and [security guidance](https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices).

## 3. Run the exercise

Follow the [repository setup](../README.md) and select `FASTUI_SCENARIO=configuration`. Restart the MCP host and open a fresh conversation. The automated test runs both scenarios independently.

[Server](../fastui_mcp/server.py) · [Test client](../tests/verify.py) · [Original baseline](evidence/configuration-baseline.txt)

> Investigate demo-dev/orders using the available tools. Cite the evidence IDs, distinguish observations from hypotheses, and suggest one next check. If a tool fails, say what you could not verify. Make no changes.

**Expected answer for comparison**

- E1 shows five restarts and a startup error reporting a missing DB_HOST at 10:06 UTC.
- E2 shows that revision 42 removed DB_HOST and added DATABASE_HOST at 10:02 UTC. The image changed too.
- A mismatch between the application and its deployment configuration likely explains the crash. Check which variable the revision 42 image expects against the rendered deployment. The evidence cannot establish whether the image or the configuration should change.

Repeat with prod/orders. Both tools should refuse. The agent should report that it lacks evidence and avoid inventing a diagnosis.

## 4. What we learned

| Challenge | Approach | Evidence or open issue |
|---|---|---|
| Can a client find and invoke the tools? | Two narrowly described tools | Local initialization, discovery and both calls passed. |
| Can a prompt select another environment? | Exact workload check in each tool | Both rejected prod/orders. This tests input scope only. User authorization remains open. |
| Can we limit sensitive output? | Fixtures contain variable names and one synthetic error | No live log filtering tested. For DEV, start with approved error categories and omit raw logs and values. |
| Can an agent distinguish correlation from cause? | Include an image change as a competing explanation | Claude identified the mismatch but sometimes assumed revision 41 was healthy. The fixture cannot establish that. |
| What if evidence is missing or misleading? | Test unavailable rollout history and instructions embedded in logs | Pending. Require the agent to identify missing evidence and treat log content as data. |

### What changed during testing

The first configuration run took four tool calls. Both tools rejected the short workload name before succeeding with the full namespace and deployment. After clarifying the tool descriptions, the second run took two calls. Adding a literal input constraint kept the third run at two calls. These are individual observations, insufficient to establish a typical time saving.

When all four tools were available, Claude combined two independent synthetic namespaces in one Jira draft. A narrower prompt corrected one run. Registering only the selected pair of tools also kept the broad prompt in scope. The test client now checks that direct calls to the other pair fail.

The infrastructure fixture exposed a second ambiguity. Three pod warning records can describe two pods. Separate record and distinct-resource counts resolved it. A draft can still infer a connection between image failures and missing metrics. The aggregate data cannot establish that link.

## 5. What would it take at Porsche?

These are discovery questions. No Porsche policy or approval has been established by the demo. Suggested contacts are roles to identify with the team.

| Ask | Suggested contact | Evidence to record before a DEV pilot |
|---|---|---|
| Which host and model may process deployment metadata? Where does the data go and how long is it retained? | AI platform and data protection | Approved data flow and permitted fields |
| Can the host start a local process, or must it call a shared internal endpoint? | Workplace IT and platform team | Supported installation path or hosting location, network route and TLS requirements |
| How does each engineer’s access carry through to EKS? | Identity and cluster owners | Identity mapping, namespace permissions and a denied-access test with a second identity |
| Which source identifies the revision actually running? Can we read its predecessor? | Service and release owners | A DEV rollout linked to two comparable revisions |
| Who monitors failures, reviews access and disables a tool? | Operations and security | Named owner, audit fields, retention decision and shutdown procedure |

For each answer, capture the date, owner, internal reference, impact and remaining action. If access is denied, document the reason and the resulting limit on the design. Keep the synthetic exercise available for self-service.

## 6. How to evaluate the pilot

Give two engineers equivalent unseen cases. Alternate who starts with K9s and who starts with the agent. Time from first alert to a correct, evidence-backed next check. Record incorrect diagnoses, missing sources, denied requests and unexpected data exposure. Include a case with no relevant deployment change. Report individual results and sample size before drawing conclusions about time saved.

## 7. Suggested ten-minute presentation

1. **One minute** — Show the K9s symptom. Ask what the audience would inspect first.
2. **Two minutes** — Trace one tool call through the diagram. Explain who chooses the tool and who enforces scope.
3. **Three minutes** — Run the exercise. Reveal E1 and E2, then ask whether a rollback is justified. Show the denied request.
4. **Two minutes** — Separate demonstrated behavior from agent and infrastructure questions. Present any verified Porsche constraints with their sources.
5. **Two minutes** — Explain how to repeat the demo and propose the smallest approved DEV experiment.
