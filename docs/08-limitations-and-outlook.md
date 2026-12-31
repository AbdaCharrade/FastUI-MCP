# 08 · Limitations and outlook

[07 · Experiments and findings](07-experiments-and-findings.md) · [Repository overview](../README.md)

When the last DEV cluster is switched off, what is worth keeping?

One answer came from a Jira draft. Claude combined two unrelated incidents in one ticket even after noticing that they belonged to different namespaces. The [experiment record](07-experiments-and-findings.md) preserves that mistake. The current server preserves the lesson. A colleague can try to call a tool from the other scenario and verify that the server refuses it, without needing a cluster or an AI account.

**Our recommendation is to keep the offline exercise, retain the standalone EKS collectors for as long as they remain useful and evaluate one ECS incident before investing in a shared service.** The next decision depends on whether engineers can reach a correct troubleshooting step faster with FastUI.

## What we can claim today

| Question | Evidence from the project | Limit of that evidence |
|---|---|---|
| Can an engineer use a custom MCP server with a managed AI host? | Claude Desktop launched our Python server and called its tools on the workstation we tested. | We did not test distribution to other devices or a centrally hosted service. |
| Can we collect useful evidence from a real environment? | Two local Python commands read DEV pod status and warning events. | The MCP server rejects live mode. No end-to-end investigation with live EKS data and Claude took place. |
| Can the agent help prepare an incident handover? | Claude summarized synthetic evidence and drafted a Jira issue in the conversation. | A reviewer still had to check scope, timing and proposed actions. FastUI has no Jira integration. |
| Did the investigation get faster? | One change to the tool descriptions coincided with a drop from four calls to two. | We did not time investigations or measure service restoration. Two fewer calls cannot establish either result. |

## Three places where an investigation can go wrong

### A snapshot can look more current than it is

The [infrastructure fixture](../fastui_mcp/fixtures/demo.json) has a fixed timestamp. Asking for an update five minutes later returns the same observation. The live collectors have a different limitation. They run separately, and each timestamps its own summary. A deployment could change between the pod and event requests.

Consider the question “Which errors occurred in the last hour?” The [DEV investigation](05-aws-eks-integration.md) produced 317,512 reported occurrences from 27 retained warning records. A timestamp on that summary says when we collected it. It cannot place those occurrences in a one-hour window. Even filtering records by their last observation would include earlier occurrences from the same records.

A future tool should answer time-bounded questions only when its source can support the requested interval. Otherwise it should state which period is unknown and return the evidence it does have. An empty result, an unavailable source and an access denial need distinct outcomes.

### Aggregation removes information an engineer may need later

We deliberately omitted resource names and raw messages from the summaries. That helped us discuss a recurring pattern, but it left a gap when we tried to connect image pull failures with autoscaler warnings. We could see both symptoms. We could not tell from the summaries whether the autoscaler targeted the affected pods.

If that question recurs, the smallest useful addition would be a local check of the target relationship. It could return a count of matching workloads and an explicit unknown result when the mapping cannot be established. This would let an engineer test the hypothesis without automatically exposing a list of internal resource names.

The [classifier](../fastui_mcp/eks/classifier.py) has a related limitation. All 27 warning records matched a rule. We never compared those labels with an independently reviewed diagnosis for each record. To evaluate accuracy, have an engineer label a representative sample locally, include ambiguous messages and record both incorrect matches and unclassified cases.

### A plausible fix can rely on a missing fact

The orders exercise gave Claude a strong clue. The application reported a missing variable that had disappeared from the deployment. The same rollout also changed the image. Nothing established that the previous revision was healthy.

A useful handover would ask the next engineer to compare the variable expected by the deployed image with the rendered configuration. A recommendation to roll back assumes more than the tools established. Keep diagnosis, ticket review and remediation as separate decisions.

## What changes with ECS?

The planned move from EKS to Amazon ECS changes the evidence available to an engineer. The first question can stay the same.

> A deployment just finished. Why is the service still below its expected capacity?

Start with a single service and a synthetic example of a task failing to start. The following table describes a possible implementation. The repository currently has no ECS collector.

| Investigation question | Evidence to examine in ECS | Interpretation |
|---|---|---|
| Is the service reaching its target? | [Service](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_Service.html) fields `desiredCount`, `runningCount` and `pendingCount`, plus deployment state | A gap is a reason to investigate. A rollout in progress can change these counts. |
| Why did a task stop? | [Task](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_Task.html) fields `stopCode`, `stoppedReason` and `stoppedAt` | Inspect the reason locally and establish whether the stop coincided with the deployment. |
| Did a container exit? | [Container](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_Container.html) fields `exitCode` and `reason`, when present | A failure before startup may leave no application exit code. Preserve that distinction. |
| Can the running tasks serve traffic? | Task health and, where applicable, the service's load balancer target health | A running task count alone cannot establish application readiness. |

For example, suppose an ECS service requests five tasks and has three running. We can report **three of five desired tasks running**. Calling that “60% ready” would quietly change the meaning of the Kubernetes report. If health evidence is missing, the report should say so.

Reuse the scenario selection, synthetic fixtures and negative tests. Give the ECS tools names that reflect service and task behavior. One sensible starting pair would be `get_service_status` and `summarize_stopped_tasks`. Both names are proposals. Keep the existing EKS scenario available so colleagues can compare the two interpretations.

## How to decide whether to go further

```mermaid
flowchart TD
    Start["Choose one recurring ECS incident"] --> Fixture["Reproduce it with synthetic evidence"]
    Fixture --> Trial["Compare manual and assisted investigation"]
    Trial --> Value{"Useful result with evidence?"}
    Value -->|No| Revise["Review missing evidence or keep the exercise offline"]
    Value -->|Yes| Review{"Approved data flow and scoped access?"}
    Review -->|Pending| Offline["Continue with synthetic data"]
    Review -->|Yes| Pilot["Pilot one service with read access"]
    Pilot --> Decide["Review findings before expanding scope"]
    classDef action fill:#E0E7FF,stroke:#4F46E5,color:#1E1B4B
    classDef decision fill:#FEF3C7,stroke:#B45309,color:#78350F
    classDef hold fill:#F1F5F9,stroke:#64748B,color:#0F172A
    classDef pilot fill:#CCFBF1,stroke:#0F766E,color:#134E4A
    class Start,Fixture,Trial action
    class Value,Review decision
    class Revise,Offline hold
    class Pilot,Decide pilot
```

### Measure the next troubleshooting decision

Prepare comparable cases with an agreed answer key. Include an image retrieval failure, a service still rolling out normally and a case where the evidence is insufficient. Give engineers the same underlying evidence in both workflows. Rotate who starts with the assistant and use different cases on the second pass so remembering the first answer does not decide the result.

Start the timer when the engineer receives the alert. Stop when they identify a correct next check and cite the observation that justifies it. In the incomplete case, correctly identifying the missing evidence counts as success. Record an unsupported conclusion as a failed case even if it arrived quickly.

| Record per trial | Why it matters |
|---|---|
| Case, workflow, model version and registered tools | Makes the comparison repeatable when the model or server changes |
| Time to a justified next check, including approvals | Captures the work the engineer actually performs |
| Correct, unsupported or out-of-scope conclusion | Exposes mistakes that a fast response can hide |
| Missing evidence, rejected calls and manual corrections | Shows where the workflow costs time or needs better inputs |

Report the number of cases, individual failures and timing for successful cases together. This measures investigation support. Measuring time to restore service would require following incidents through remediation and recovery.

### Keep the first live pilot small

Use the [governance questions](06-security-and-governance.md#decisions-for-a-porsche-pilot) to review a sample output with the project owner. Agree on the permitted fields, destination and retention before enabling live model access. Test a narrowly scoped identity against an allowed target and a target it must be denied. The privileged profile used for local DEV exploration is unsuitable as a shared service identity.

A shared endpoint would make sense if multiple teams need the same maintained tools and someone owns deployment, access reviews, monitoring and incident response. Before moving beyond local stdio, decide how a request is tied to an individual and how access can be revoked. A central service that gives every caller the same broad permissions would undo the scope controls we worked to establish.

### Leave Jira at the draft stage

The existing workflow already produces a handover an engineer can review. No Jira credentials are needed to demonstrate it. If the team later wants to find related incidents, evaluate a separately approved read-only search with a limited project scope. Creating or updating tickets would be a separate decision. It is outside this pilot.

## When the EKS environment is retired

Remove obsolete local contexts and project-specific settings through the team's normal retirement process. Mark the live EKS walkthrough as historical when the target is no longer available. Keep the synthetic fixtures, the [verification client](../tests/verify.py) and the [collector tests](../tests/test_collectors.py). They still let a new colleague investigate a failed rollout, challenge a proposed fix and check that tools from another scenario stay inaccessible.

If the team takes only one practice into the next platform, keep the question we used to review the rollback recommendation. **Which observation justifies the action we are about to take?**
