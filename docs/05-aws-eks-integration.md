# 05 · AWS EKS integration

[04 · Implementation](04-implementation.md) · [Repository overview](../README.md)

All 31 nodes reported `Ready`. When we looked at the application namespace, only 2 of 15 pods were ready.

Both observations came from the same DEV cluster. The first came from a cluster-wide check with `kubectl`. The second came from our Python collector. If we had stopped at the node list, we would have missed the issue we wanted to investigate.

This chapter follows that investigation from the first sign-in to the point where the evidence ran out. The figures are historical observations from 30 December 2026. We've omitted account identifiers, resource names and event messages.

## Where the integration ends

We ran the live collectors from a terminal on an engineer's workstation. The health collector listed pods in one namespace. The event collector listed warnings in that namespace and classified their messages locally. Neither command retrieved application logs or node logs.

The FastUI MCP server continued to use synthetic data. The five pods in the [demo snapshot](../fastui_mcp/fixtures/demo.json) are fictional. **Claude did not query EKS through FastUI during this investigation.** Keeping the two paths separate also makes the exercise reproducible after the planned migration to ECS.

## Establishing access

The first AWS request failed before we reached Kubernetes. The CLI profile existed, but its SSO session was missing. Signing in restored access to the EKS management API. We then had to establish whether the same workstation could reach the Kubernetes API and read the resources we needed.

| Question | Check used in DEV | What a successful check establishes |
|---|---|---|
| Which AWS identity is active? | `aws sts get-caller-identity` with the selected profile | The account and role for that CLI invocation |
| Can we locate the cluster? | `aws eks describe-cluster` | Access to cluster metadata, including endpoint configuration |
| Is the Kubernetes API reachable? | A successful namespace or pod listing through the dedicated context | The client reached the endpoint, authenticated and was allowed to perform that particular operation |
| Can the collectors read their inputs? | `kubectl auth can-i list pods` and `kubectl auth can-i list events` in the application namespace | Whether the current identity has the two list permissions used by the collectors |

Creating a dedicated kubeconfig kept the exercise separate from the engineer's usual cluster selection. The example below assumes the three shell variables have already been set to approved project values. The AWS CLI does not read the repository's `.env` file. Use a fresh file path for the exercise and the same path and alias in `KUBECONFIG` and `KUBE_CONTEXT` in your local configuration.

```bash
aws eks update-kubeconfig \
    --profile "${AWS_PROFILE:?Set the approved AWS profile}" \
    --region "${AWS_REGION:?Set the cluster region}" \
    --name "${EKS_CLUSTER:?Set the cluster name}" \
    --kubeconfig "$HOME/.kube/fastui-eks" \
    --alias fastui-dev
```

This writes a local file and selects the context in that file. In our setup the Kubernetes client used the credential command in the kubeconfig to obtain an EKS token. We used the engineer's SSO identity. The cluster IAM role displayed by `describe-cluster` belongs to the EKS control plane and was not needed as a login role. See the [AWS kubeconfig guide](https://docs.aws.amazon.com/eks/latest/userguide/create-kubeconfig.html).

The [connection code](../fastui_mcp/eks/connection.py) checks live mode, file existence, the selected context's cluster ARN format, region and cluster name. It does **not** check the account number or independently confirm the endpoint or effective identity. Before running a collector, review the target and credential command in the trusted kubeconfig. An identical region and cluster name can occur in two accounts.

The DEV exercise used an existing privileged profile. We created no new IAM role or policy. The collectors issue read requests, but the profile can carry wider permissions. The preliminary node and namespace inventory also used wider access than the two collectors require.

## Collecting the evidence

After completing the [local EKS configuration checks](03-installation-and-configuration.md#5-optional-local-eks-configuration), run the collectors separately from the repository root with the virtual environment active.

```bash
FASTUI_MODE=live FASTUI_SCENARIO=infrastructure python -m fastui_mcp.eks.health
FASTUI_MODE=live FASTUI_SCENARIO=infrastructure python -m fastui_mcp.eks.events
```

Each command opens its own Kubernetes client, issues a namespaced list request with a ten-second request timeout and prints a JSON summary. The timestamp is generated when the summary is built. The two commands do not produce a single synchronized snapshot.

```mermaid
flowchart TB
    API["Kubernetes API · one namespace"]
    API -->|List pods| Pods["Pod objects"]
    API -->|List Warning events| Events["Event objects"]
    Pods --> Ready["Count phases and Ready conditions per pod"]
    Pods --> Waiting["Count waiting reasons per regular container"]
    Events --> IDs["Deduplicate resource UIDs"]
    Events --> Counts["Count records and sum occurrences"]
    Events --> Labels["Classify message text locally"]
    Ready --> Health["Health summary"]
    Waiting --> Health
    IDs --> Warnings["Warning summary"]
    Counts --> Warnings
    Labels --> Warnings
    classDef source fill:#E0E7FF,stroke:#4F46E5,color:#1E1B4B
    classDef operation fill:#F1F5F9,stroke:#64748B,color:#0F172A
    classDef output fill:#CCFBF1,stroke:#0F766E,color:#134E4A
    class API,Pods,Events source
    class Ready,Waiting,IDs,Counts,Labels operation
    class Health,Warnings output
```

### Why one fewer backoff did not mean recovery

The [health collector](../fastui_mcp/eks/health.py) checks each pod's `Ready` condition independently of its phase. It then loops over regular container statuses to count waiting reasons. These are different units. One pod can contribute several waiting containers.

| UTC | Pods ready | Pods pending | Containers in `ImagePullBackOff` | Containers in `ErrImagePull` |
|---|---:|---:|---:|---:|
| 13:35:41 | 2 of 15 | 13 | 13 | 0 |
| 13:36:20 | 2 of 15 | 13 | 12 | 1 |

The drop from 13 to 12 in the fourth column might look like a recovery. Readiness stayed at 2 of 15. Kubernetes retries failed image pulls with increasing delays, so the change is consistent with another pull attempt. The summaries omit pod identifiers, which prevents us from tracing an individual container across those 39 seconds. See [Kubernetes image pull behavior](https://kubernetes.io/docs/concepts/containers/images/#imagepullbackoff).

For this incident, an application log search would have been a poor first step. A container waiting for its image cannot produce startup logs for that attempt. The next useful evidence came from Kubernetes events.

### What 317,512 occurrences meant

At 13:58:28 UTC, the [event collector](../fastui_mcp/eks/events.py) returned 27 warning records referencing 23 distinct resource UIDs. The reason counters summed to 317,512 occurrences.

| Event reason | Records | Reported occurrences |
|---|---:|---:|
| `Failed` | 17 | 264,372 |
| `FailedGetResourceMetric` | 10 | 53,140 |
| **Total** | **27** | **317,512** |

A warning can recur many times in one record. The collector uses the series count when available, otherwise the event count, with a fallback of one. It counts a resource once by UID even if several records refer to it. A record without a UID contributes to the record total but cannot increase the distinct-resource count.

The large number answers a narrow question. It is the sum of the counters on records available at collection time. It cannot tell us how many failures happened in the last hour, how many incidents occurred or when the first pod became unavailable. Kubernetes retains events for a limited time and treats them as supplementary diagnostic evidence. See the [Kubernetes Event API](https://kubernetes.io/docs/reference/kubernetes-api/core/event-v1/).

### What the messages added

The reason `Failed` gives an engineer little direction. The [classifier](../fastui_mcp/eks/classifier.py) checks message text locally and assigns one label per record. These were the results for the same 27 warnings.

| Category | Records | What to check next |
|---|---:|---|
| `IMAGE_NOT_FOUND` | 4 | Compare the exact image reference in the workload with what the registry contains. |
| `IMAGE_PULL_FAILED` | 13 | Inspect the underlying pull error locally before deciding whether to investigate registry access, connectivity or another cause. |
| `METRICS_UNAVAILABLE` | 10 | Identify the autoscaler's target and check whether resource metrics are available for those pods. |

Four records labeled `IMAGE_NOT_FOUND` do not establish that four different images were missing. The classifier sees text, and the summary omits image references. All 27 records matched a rule in this sample. That tells us about coverage, not whether every label was correct.

There is a similar limit on the autoscaler diagnosis. The HorizontalPodAutoscaler (HPA) uses metrics for its target workload. We would need the HPA target, the matching pods and the metrics available at the time to establish a link with the image failures. The summaries contain no such mapping. See [how Kubernetes handles missing metrics](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/).

## What we could hand over to the on-call engineer

> At 13:36 UTC, 2 of 15 pods were ready in the application namespace. Container statuses showed image pull failures and backoff. At 13:58 UTC, warning records still contained image retrieval errors. Check the image reference on an affected pod against the registry first. Investigate missing autoscaling metrics separately until the target workloads can be matched.

That is as far as the collected evidence takes us. The team knew the cluster was approaching retirement, but that context alone could not establish why a particular image pull failed. We made no changes to workloads, registry permissions or scaling policies.

The summaries omit raw messages and individual resource names. They still contain the namespace, timestamps and operational details. Keep live output within the approved environment. The synthetic exercise remains the path for demonstrating the workflow to colleagues.
