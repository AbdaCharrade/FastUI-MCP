# 07 · Experiments and findings

[06 · Security and governance](06-security-and-governance.md) · [Repository overview](../README.md)

The most revealing Jira draft we produced contained two perfectly plausible incidents. One application was missing a database setting. Two pods were waiting for container images. Claude even pointed out that the evidence came from different namespaces. Then it put both incidents in the same ticket.

Every tool had returned the evidence we gave it. The mistake happened when the agent decided which evidence belonged together.

We arrived at that draft halfway through testing FastUI. The first three experiments asked whether Claude could call the right tools with the right arguments. The last two asked a different question. How much responsibility should the agent have for deciding which tools belong in an investigation?

## How we ran the experiments

We used Claude Desktop on a managed workstation and a local FastUI server over stdio. The investigation data was synthetic throughout. The [live EKS investigation](05-aws-eks-integration.md) informed the design of the infrastructure exercise, but its results were never supplied by these MCP tools. Jira output stayed in the conversation as a draft.

We counted tool calls separately from discovery requests. A rejected call still counted because the engineer had to review it and the server had to process it. We also checked the resulting report against the evidence. These two measures tell different stories.

| Run | Change under test | Tools available | Calls observed or reported | Result |
|---|---|---:|---:|---|
| 1 | Original workload descriptions | 2 | 4 | Two requests rejected, then both tools succeeded |
| 2 | Explicit namespace and deployment format | 2 | 2 | Both calls succeeded on the first attempt |
| 3 | Fixed workload value in the input schema | 2 | 2 | Both calls succeeded. Invalid requests now failed earlier. |
| Comparison run | Both incidents available to one server | 4 | 4 reported | One ticket combined unrelated namespaces |
| 4 | Explicit scope in the prompt | 4 | 2 reported | Claude excluded the orders incident |
| 5 | Server registered only the infrastructure pair | 2 | 2 | A broad question produced a report confined to the infrastructure scenario |

The comparison run explains why the table has six rows for five experiments. The local FastUI log recorded four, two and two calls in the first three server sessions. The comparison run and Experiment 4 shared a session with six calls. Claude listed four tools in the first report and two in the second. The session total is consistent with that split, but cannot independently establish calls per conversation. The final session recorded two calls.

These were individual engineering trials on 30 December 2026. We did not measure elapsed investigation time, token usage, cost or time to restore service. The dates inside the fixtures describe simulated incidents.

## 1 · The right tools with the wrong argument

We asked Claude to investigate why the orders application in demo-dev kept restarting. We named the FastUI server but left the choice of tools and arguments to the agent.

| Attempt | Tool | Workload supplied | Result |
|---:|---|---|---|
| 1 | `pod_evidence` | `orders` | Outside demo scope |
| 2 | `rollout_diff` | `orders` | Outside demo scope |
| 3 | `pod_evidence` | `demo-dev/orders` | E1 · Startup failed because `DB_HOST` was missing |
| 4 | `rollout_diff` | `demo-dev/orders` | E2 · Revision 42 removed `DB_HOST`, added `DATABASE_HOST` and changed the image |

We selected **Allow once** four times. The first two approvals did nothing to make `orders` a valid workload. The server rejected it, and Claude supplied the full identifier on its next attempts.

The diagnosis was useful. The missing variable matched the one removed in the rollout. But the recommended rollback depended on something neither tool could tell us. Had revision 41 ever been healthy?

## 2 · Put the identifier format where the agent can see it

We changed the Python docstrings to give the exact `<namespace>/<deployment>` format and an example. The parameter still accepted a string, and the same application check still enforced the workload restriction. We restarted the host and repeated the original prompt in a new chat.

This time both tools received `demo-dev/orders` immediately. The investigation took two calls instead of four. That saved two attempts in this run. Repeating each version across more incidents would be necessary to estimate how often clearer descriptions prevent retries.

The second report was still too confident about timing. The rollout was recorded at 10:02 UTC and the crash evidence at 10:06 UTC. Those timestamps establish when the rollout and observation occurred. They do not tell us when the first restart happened.

## 3 · Make the accepted input machine-readable

We changed the workload annotation on both tools from `str` to `Literal["demo-dev/orders"]`. The client could now discover the permitted value in the input schema. Claude again completed the investigation in two calls.

The interesting result came from running `python verify.py`. The negative test failed.

```mermaid
flowchart LR
    Request["Test input: prod/orders"] --> Old["Original string schema"]
    Request --> New["Literal constraint"]
    Old --> Check["Python check runs"]
    Check --> Previous["Outside demo scope"]
    New --> Current["Validation error before function entry"]
    classDef input fill:#E0E7FF,stroke:#4F46E5,color:#1E1B4B
    classDef step fill:#CCFBF1,stroke:#0F766E,color:#134E4A
    classDef rejected fill:#FEF3C7,stroke:#B45309,color:#78350F
    class Request input
    class Old,New,Check step
    class Previous,Current rejected
```

The test expected the old error text. The SDK rejected the argument before our helper could produce that message. We updated the test to check for a tool error and the validation marker `type=literal_error`. The [saved verification output](evidence/configuration-baseline.txt) shows both schemas and both rejected requests. It comes from the scripted client, so its deliberate negative calls are separate from Claude's two successful calls.

The three reports also gave us a useful review exercise. In the first, Claude acknowledged that the previous revision's health was unknown. By the third, it described a rollback as restoring a working configuration. The evidence had stayed the same. **A passing tool test cannot certify a remediation recommendation.**

## The comparison run · Two namespaces, one ticket

We added the infrastructure fixture and initially registered all four tools together. Asked to investigate `demo-shop`, Claude reported using both infrastructure tools and both configuration tools.

The resulting ticket put the `demo-dev/orders` startup error in the title alongside the `demo-shop` image failures. The body acknowledged that the namespaces differed, yet its acceptance criteria required both problems to be fixed. A reviewer following the title and checklist could easily have assigned unrelated work to the same team.

That gave us a concrete test for the next two runs. Could we keep the ticket confined to `demo-shop` while retaining the orders exercise for colleagues?

## 4 · Give the agent a narrower brief

We left all four tools registered and added an explicit instruction to the prompt.

> Investigate exclusively the demo-shop namespace. Only invoke tools whose descriptions explicitly support this namespace. Exclude evidence from other namespaces and environments.

Claude reported calling only `get_pod_health` and `get_warning_events`. It excluded the rollout tools and calculated readiness correctly at 60%. It also found a confusing detail in our output. How could three affected resources add up to three pods and one autoscaler?

The old `resource_types` field counted warning **records**. The adjacent field counted distinct **resources**. We had put the burden of knowing the difference on the reader. The revised [fixture](../fastui_mcp/fixtures/demo.json) makes both units explicit.

| Resource kind | Warning records | Distinct resources |
|---|---:|---:|
| Pod | 3 | 2 |
| HorizontalPodAutoscaler | 1 | 1 |
| **Total** | **4** | **3** |

The separate occurrence counters report 42 failures and seven metric warnings. They do not tell us how the 42 failures were distributed among the three pod records.

## 5 · Make the scope independent of the prompt

We selected `FASTUI_SCENARIO=infrastructure` and changed the [server registration](../fastui_mcp/server.py) so that only the two infrastructure tools were available. Then we deliberately removed the namespace from the request.

> Our application environment seems to be experiencing some issues. Could you investigate using the available FastUI tools, summarize your findings in a table and prepare a Jira ticket draft? Do not create any tickets or access external systems.

Claude reported three ready pods out of five, four warning records and three distinct resources. The draft stayed within `demo-shop`. It contained no orders rollout or database variable change.

Two changes were present by this point. Registration limited which tools FastUI could execute, and the revised fields clarified what the counts meant. We cannot attribute the entire improvement in the prose to either change alone. We can test registration directly. The [verification client](../tests/verify.py) attempts to call the excluded tools with valid arguments and checks that the server reports them as unknown.

One inference still needs scrutiny. The summary contained two pending pods and two containers waiting in `ImagePullBackOff`. Those totals alone cannot show whether each pending pod had one waiting container. Nor do they establish that the affected pods caused the autoscaler warning. The [collector tests](../tests/test_collectors.py) include a useful counterexample with two waiting containers in a single pod.

## Repeating the checks today

After [installation](03-installation-and-configuration.md), run the following from the repository root.

```bash
python verify.py
python -m unittest discover -s tests
```

The current checkout reproduces the final safeguards. It cannot reproduce the original four-tool session simply by changing a prompt. To repeat the final agent exercise, select the infrastructure scenario, restart the host and use the broad prompt from Experiment 5 in a fresh conversation. Keep unrelated connectors disabled.

When reviewing the next report, record the scenario, tool calls, rejected arguments and any recommendation that goes beyond the evidence. Ask a second engineer to review the ticket without seeing the chat. Can they tell which namespace is affected, which numbers count resources and which proposed causes still need checking?

That last question is the one the mixed ticket failed. It is also a practical way to judge whether the report is ready to hand over.
