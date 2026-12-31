# 06 · Security and governance

[05 · AWS EKS integration](05-aws-eks-integration.md) · [Repository overview](../README.md)

An engineer can read a warning in the Kubernetes console. The same engineer can run a custom MCP server in a company-managed AI application. Can they ask the model to explain that warning?

We verified both capabilities separately. **Whether the model may process the warning is still an open question.** The answer depends on the data in the warning, where it will be processed and which uses the project has approved.

This distinction shaped the FastUI implementation. We demonstrated the investigation in Claude Desktop with synthetic evidence. We ran the EKS collectors separately in a terminal. The project has no documented approval for sending live Porsche infrastructure data to the model.

## What we verified in the project

| Observation | What it establishes | What remains open |
|---|---|---|
| A local Python MCP server started in the MHP-managed Claude Desktop installation used for the exercise. | That installation could launch our server and invoke its tools. | Whether the same configuration is supported for other users, devices or a team-wide rollout. |
| An engineer authenticated through AWS SSO and read DEV pods and events. | The existing identity had sufficient access for the investigation. | Which narrower permissions a pilot identity should receive and who reviews them. |
| The local collector grouped warning messages into diagnostic categories. | We could investigate recurring failures without printing the original messages in the summary. | Whether any of the remaining fields may be shared with a model provider. |
| Claude prepared a Jira draft from synthetic evidence. | The host could format a proposed ticket from tool results. | Any authorization to read or write Jira through an integration. That was outside the exercise. |

These observations apply to the setup we tested. They do not establish Porsche policy. For example, an administrator can manage a directory of approved desktop extensions. Seeing an existing integration in that directory does not establish permission to distribute a custom server. See [Anthropic’s desktop extension controls](https://support.claude.com/en/articles/12592343-enabling-and-using-the-desktop-extension-allowlist).

## What “Allow once” actually approved

During the first investigation, Claude requested permission to call `pod_evidence` with the workload `orders`. We accepted. The server rejected the argument because the demo required `demo-dev/orders`.

That was a useful failure. The person at the keyboard had approved one attempted call. The server still checked the input. If the tool had been connected to a live cluster, the cluster would also have had to authorize the request. A separate data-handling decision would have been needed before returning the result to the host.

```mermaid
flowchart TB
    subgraph Demo["Current MCP demonstration"]
        Host["Claude Desktop"] -->|Tool request| Server["Scenario and input checks"]
        Server -->|Allowed| Fixture["Synthetic evidence"]
        Fixture -->|Tool result| Host
        Server -->|Rejected| Error["Unknown tool or invalid input"]
    end
    subgraph Live["Separate DEV investigation"]
        Engineer["Engineer in terminal"] --> Collector["Local collector"]
        Collector <-->|Authenticated requests| Cluster["EKS API"]
        Collector --> Summary["Local summary"]
    end
    Summary -.-> Review["Open decision: which fields may leave this environment?"]
    classDef caller fill:#E0E7FF,stroke:#4F46E5,color:#1E1B4B
    classDef local fill:#CCFBF1,stroke:#0F766E,color:#134E4A
    classDef stop fill:#FFE4E6,stroke:#BE123C,color:#881337
    classDef pending fill:#FEF3C7,stroke:#B45309,color:#78350F
    class Host,Engineer caller
    class Server,Fixture,Collector,Cluster,Summary local
    class Error stop
    class Review pending
    style Demo fill:#F8FAFC,stroke:#94A3B8,color:#1E293B
    style Live fill:#F8FAFC,stroke:#94A3B8,color:#1E293B
```

The dotted line represents a decision for a future pilot. **No code forwards the local summary to Claude.** Copying the output into a chat, uploading a screenshot or pasting it into a ticket would move the data outside that boundary just as effectively as a tool call.

## Where the current controls stop

### Tool registration limits what FastUI can do

The [server](../fastui_mcp/server.py) refuses to start in live mode and registers only the two functions for the chosen scenario. In the infrastructure demo, a direct call to `rollout_diff` fails even if the caller knows the function name and supplies a valid argument. The [verification client](../tests/verify.py) exercises that case.

There is no FastUI tool for running arbitrary shell commands, changing a deployment or creating a Jira issue. Other tools enabled in the host have their own permissions. For a draft-only exercise, enable only FastUI and review the tools requested during the conversation. A sentence in a prompt cannot revoke permissions held by another connector.

The server process itself runs on the workstation. Review the launcher, dependencies and configured command before enabling a local server. A tool list describes the interface exposed to the client. It does not sandbox the Python process. The [MCP security guidance](https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices) covers the risks of running local servers.

### A read-only collector can run under a privileged identity

The DEV exercise used an existing administrator profile. We created no IAM role or policy. The two collectors issue list requests, but an engineer running other code with the same credentials may have much broader access.

For a proposed pilot, start with the operations the collectors actually perform.

| Collector | Kubernetes resource | Verb | Scope |
|---|---|---|---|
| [Pod health](../fastui_mcp/eks/health.py) | Core API `pods` | `list` | One approved namespace |
| [Warning summary](../fastui_mcp/eks/events.py) | Core API `events` | `list` | One approved namespace |

These are the data reads to review with the cluster owner. Authentication, API discovery and kubeconfig setup may have separate prerequisites. Neither collector requires reading Secrets, fetching `pods/log`, executing commands in a container or listing all nodes. The earlier node inventory was a separate troubleshooting step.

A namespace argument or a `type=Warning` selector narrows a request. Neither limits the identity’s underlying rights. Before a pilot, verify both an allowed read and a denied read outside the intended namespace using the proposed identity. Review the effective grants across [EKS access management](https://docs.aws.amazon.com/eks/latest/userguide/cluster-auth.html) and [Kubernetes RBAC](https://kubernetes.io/docs/concepts/security/rbac-good-practices/). The prototype has not demonstrated that least-privilege setup.

### Local settings protect against some mistakes

The [connection module](../fastui_mcp/eks/connection.py) checks the selected context's cluster ARN format, region and cluster name. Two accounts can use the same name in the same region. The code does not independently check the account ID, endpoint or effective role. An engineer still needs to verify the target and the credential command in the trusted kubeconfig.

Git ignores `.config/.env`. Only [the template](../.config/.env.example) belongs in source control. An ignore rule does not encrypt a file, remove prior commits or prevent a process from reading it. Keep credentials and SSO tokens out of both files. Before sharing a fork or a screenshot, check the history and visible terminal output for identifiers as well as secrets.

## Which data would a model actually need?

Take the question “Are image pulls failing repeatedly?” An engineer can often answer it with a category, a record count and an observation time. The registry hostname, account number and repository path add little at that stage. An engineer who needs to verify the exact image tag can inspect it locally.

The [classifier](../fastui_mcp/eks/classifier.py) turns message text into predefined labels. Unrecognized text becomes `UNCLASSIFIED` and an absent message becomes `UNKNOWN`. This reduces how much text reaches the summary. The Kubernetes client still receives full objects in memory.

| Data | Current handling | Proposed treatment for an initial model-assisted pilot |
|---|---|---|
| Raw warning messages, resource names and UIDs | Processed locally and omitted from the aggregate report | Keep local, including during error handling. |
| Namespace, event reasons and container waiting reasons | Included in local output | Replace the namespace with an alias and map reasons to reviewed values. |
| Diagnostic categories, counts and timestamps | Included in local output | Review a small example payload with the data owner. Agree on the necessary time precision. |
| Exceptions, debug logs and screenshots | Outside the classifier’s output contract | Review separately. An API error can reveal details that the successful summary omits. |

The last column is a proposal. No live field has been approved for transmission through this project. For a pilot, build the outbound payload from an explicit list of permitted fields and test that unexpected fields stay local.

Event text and future log sources also deserve attention because they can contain instructions written by someone other than the engineer. A message asking an agent to upload a file is evidence to inspect, never authorization to act. A useful offline test would put such a sentence in a synthetic warning and check that only a diagnostic label survives. See [OWASP’s guidance on indirect prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/).

## Human review before action

In one synthetic investigation Claude recommended restoring the “previous working configuration.” The tools showed a configuration change and a startup failure. They supplied no health evidence for the preceding revision. A reviewer could spot the gap by asking one question.

> Which observation tells us that revision 41 was healthy?

The same check applies to a Jira draft. Confirm the namespace, the observation time and the evidence behind the proposed priority. Keep hypotheses separate from acceptance criteria. For example, asking an engineer to verify the image reference leaves room for several causes. Requiring a credential change assumes the diagnosis is already known.

## Decisions for a Porsche pilot

The following are questions to take to the project team. The suggested contacts describe responsibilities, not a confirmed Porsche approval process.

| Decision | Who could clarify it | Evidence worth recording |
|---|---|---|
| May this managed host and model process the proposed fields for this project? | Project data owner, AI platform and data protection contacts | Reviewed example payload, permitted purpose, processing location, retention and deletion terms |
| How may the server be installed and updated? | Workplace IT and platform owner | Supported deployment method, reviewed version, update owner and removal procedure |
| Whose identity reaches the target environment? | Identity and cluster owners | Account and namespace scope, effective permissions and results of allowed and denied access tests |
| What happens if a tool returns sensitive data? | Operations and security contacts | Named responder, way to disable access, audit fields, log access and retention period |
| Is a live EKS pilot still worthwhile before retirement? | Service owner and migration team | Decision to proceed, defer or evaluate an ECS integration with its own access review |

Record the decision date, scope, owner and internal reference alongside each answer. A decision to defer live EKS access is a useful outcome. The team can still reproduce the investigation, evaluate reports and teach tool isolation without operating a new service on a retiring platform.
