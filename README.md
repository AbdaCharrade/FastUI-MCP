# FastUI MCP

Investigate two simulated Kubernetes incidents from an MCP client. The server exposes **two tools per scenario** so evidence from different namespaces stays separate. After setup, the demo runs without AWS credentials, a cluster or a model.

The repository also includes **standalone EKS diagnostics**. They run locally through the Kubernetes API. The MCP server rejects live mode. No tool creates Jira issues or changes a deployment.

[Knowledge Share and experiment findings](docs/knowledge-share.md) · [Synthetic snapshot](fastui_mcp/fixtures/demo.json) · [MCP verification](tests/verify.py)

For the full walkthrough, clone the repository so you can inspect the fixtures and run the tests. If you only need the demo server, you can [pull the prebuilt image](#pull-the-prebuilt-image).

## Run the offline exercise

From the repository root on macOS or Linux, use Python 3.15 (tested with 3.15.3). The initial installation needs access to a package index.

```bash
python3 -m venv .venv-mcp
source .venv-mcp/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python verify.py
python -m unittest discover -s tests
python -m fastui_mcp.eks.classifier
```

The verifier starts a separate server for each scenario, checks tool discovery and responses, then attempts calls outside each scenario. “Unavailable as expected” means isolation worked. The unit tests use simulated Kubernetes responses. The classifier checks eight sample messages.

## Optional Docker build from your checkout

From the repository root, use Docker with BuildKit to test both scenarios and build the offline server. The first build needs registry and package index access. No local Python installation is required.

```bash
docker build --target verify -f docker/Dockerfile .
docker build -t fastui-mcp:local -f docker/Dockerfile .
docker run --rm -i --network none --read-only fastui-mcp:local
```

The last command waits for an MCP client on standard input. For desktop use, set the command to the absolute path of Docker and use the following arguments instead of the Python launcher. Keep `-i` and omit `-t` so the protocol stream stays intact.

```json
["run", "--rm", "-i", "--network", "none", "--read-only", "-e", "FASTUI_SCENARIO=infrastructure", "fastui-mcp:local"]
```

Change the scenario to `configuration` for the orders exercise. The image excludes the local environment file, live EKS collectors and AWS credentials. No ports or volumes are required. To replace the synthetic snapshot, insert `-v /absolute/path/demo.json:/app/fastui_mcp/fixtures/demo.json:ro` before the image name. Use only synthetic data.

## Pull the prebuilt image

The [GHCR package](https://github.com/users/AbdaCharrade/packages/container/package/fastui-mcp) is private. With package read access, you can run both demos without cloning the repository or installing Python. Docker selects the Linux ARM64 or AMD64 image automatically.

If you haven't signed in to GHCR, run `docker login ghcr.io -u YOUR_GITHUB_USERNAME`. At the password prompt, enter a [GitHub personal access token (classic) with `read:packages`](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry#authenticating-to-the-container-registry).

```bash
docker pull ghcr.io/abdacharrade/fastui-mcp:1.0.0
docker run --rm -i --network none --read-only ghcr.io/abdacharrade/fastui-mcp:1.0.0
```

The server waits silently for an MCP client. Press Ctrl+C to stop a manual run. For Claude Desktop, use the [Docker arguments above](#optional-docker-build-from-your-checkout) with `ghcr.io/abdacharrade/fastui-mcp:1.0.0` in place of `fastui-mcp:local`. The host starts the container itself. The following file-based setup applies only to a Python checkout.

## Choose a scenario

Without a configuration file the server starts in infrastructure demo mode. To customize it, copy the template once. Existing shell variables take precedence.

```bash
cp -n .config/.env.example .config/.env
python -m fastui_mcp.config
```

Keep `FASTUI_MODE=demo` and choose one value for `FASTUI_SCENARIO` in the local file.

| Scenario | Tools | Evidence |
|---|---|---|
| `infrastructure` | `get_pod_health`, `get_warning_events` | A fixed demo-shop snapshot with 3 of 5 pods ready, four warning records and three affected resources |
| `configuration` | `pod_evidence`, `rollout_diff` | A startup error and a rollout change for the exact workload `demo-dev/orders` |

### Connect Claude Desktop

Add the following entry to the existing `mcpServers` object, replacing both paths with absolute paths on your computer. Preserve any other settings. If FastUI is already configured, the root launcher is unchanged.

```json
{
  "mcpServers": {
    "fastui-mcp": {
      "command": "/absolute/path/FastUI-MCP/.venv-mcp/bin/python",
      "args": ["/absolute/path/FastUI-MCP/server.py"]
    }
  }
}
```

Restart the host after changing scenarios and open a fresh chat. Disable unrelated connectors for the exercise. In infrastructure mode, try this prompt.

> Investigate application health using only FastUI. Show readiness, warning records, distinct resources and cumulative occurrences in a table. Separate confirmed findings from hypotheses. Draft a Jira issue in Markdown here. Do not contact external systems or create a ticket.

Check whether the answer labels the snapshot as synthetic. The two waiting containers and two pending pods are aggregate counts. They cannot establish which container belongs to which pod. A missing metrics warning alone cannot establish its cause.

## How data flows

```mermaid
flowchart LR
    Host["Claude Desktop or verify.py"] <-->|stdio| Server["server.py"]
    Server --> Scope{"Selected demo"}
    Scope -->|infrastructure| Snapshot["demo-shop JSON"]
    Scope -->|configuration| Orders["demo-dev/orders evidence"]
    CLI["Local EKS commands"] -->|read| API["Kubernetes API"]
    CLI --> Summary["Local JSON summary"]
    classDef host fill:#E0E7FF,stroke:#4338CA,color:#1E1B4B
    classDef demo fill:#CCFBF1,stroke:#0F766E,color:#134E4A
    classDef live fill:#FEF3C7,stroke:#B45309,color:#78350F
    class Host,Server host
    class Scope,Snapshot,Orders demo
    class CLI,API,Summary live
```

## Run EKS diagnostics locally

Use an authorized AWS CLI profile, an active SSO session and a trusted, dedicated EKS kubeconfig. Fill in the project-specific settings in [the template](.config/.env.example) **only in your local copy**. Keep the demo as the default. Set live mode for individual commands.

| Local variables | Purpose |
|---|---|
| `AWS_PROFILE`, `AWS_REGION` | SSO profile and expected EKS region |
| `EKS_CLUSTER`, `KUBECONFIG` | Expected cluster name and dedicated kubeconfig path |
| `KUBE_CONTEXT`, `KUBE_NAMESPACE` | Selected context and application namespace |

The kubeconfig context must reference the standard EKS cluster ARN. Verify its account and authentication profile before running. The client checks region and cluster name. The effective identity and permissions depend on the kubeconfig credential command, AWS session and Kubernetes authorization. Use a principal permitted to list pods and events in the selected namespace.

```bash
FASTUI_MODE=live FASTUI_SCENARIO=infrastructure python -m fastui_mcp.eks.health
FASTUI_MODE=live FASTUI_SCENARIO=infrastructure python -m fastui_mcp.eks.events
```

- **Health** counts readiness and phases per pod and waiting reasons per regular container. A running pod can still be unready.
- **Events** groups retained warnings by kind, reason and diagnostic category. Resource counts deduplicate known UIDs. Occurrences use the series count when present, then the event count, defaulting to one. They do not measure a fixed time window.
- **Classification** matches keywords locally. Unrecognized text becomes `UNCLASSIFIED`. Missing text becomes `UNKNOWN`. The output omits raw messages and individual resource names. Namespace and reason fields remain visible.

Neither collector reads application or node logs. Keep live output local until its use with an AI provider is approved. Never commit credentials, private configuration or live captures.

## Repository layout

| Path | Responsibility |
|---|---|
| `server.py`, `verify.py` | Stable entry points for the host and local verification |
| `fastui_mcp/` | Configuration, MCP registration and synthetic fixtures |
| `fastui_mcp/eks/` | Connection checks, health, warning aggregation and classification |
| `tests/` | MCP integration checks and offline collector tests |
| `docs/` | Knowledge Share draft and original synthetic baseline |
| `pyproject.toml`, `requirements.txt` | Ruff settings and pinned Python dependencies |

After moving from MCP-1, use `python -m fastui_mcp.config` and `python -m fastui_mcp.eks.<module>` in place of the old root config and EKS module paths.
