# 03 · Installation and configuration

[02 · Architecture](02-architecture.md) · [Repository overview](../README.md)

Start with a question you can answer from the terminal. Can a client launch FastUI, discover the right tools and get a response? Once that works, the only thing Claude Desktop needs is the same Python interpreter and the same server script.

The first two sections get you to a working demo. You can stop there if you only want to explore the code. The Claude Desktop walkthrough uses macOS, and the optional EKS section is for engineers who already have access to an approved environment.

## 1. Set up a local copy

You need Git, Python 3.15 with `venv` and access to a Python package index for the initial installation. We tested the commands with Python 3.15.3 on macOS. The demo uses synthetic data and needs no AWS account, VPN connection to a cluster or model API key.

Copy the clone URL from the repository or your fork. Replace the quoted placeholder below. If you already have a checkout, open a terminal at its root and skip the clone.

```bash
git clone "<repository-url>" FastUI-MCP
cd FastUI-MCP
python3 --version
```

Create the virtual environment once, in the directory where you intend to keep the project.

```bash
python3 -m venv .venv-mcp
source .venv-mcp/bin/activate
python -c "import sys; print(sys.executable)"
python -m pip install -r requirements.txt
python -m pip check
```

The interpreter path should end in `FastUI-MCP/.venv-mcp/bin/python`. Using `python -m pip` installs the [pinned dependencies](../requirements.txt) into that interpreter. For a new terminal session, run the activation command again. In PyCharm, select the same interpreter for the project.

## 2. Verify the demo before connecting a host

Run these commands from the directory containing [verify.py](../verify.py).

```bash
python -m fastui_mcp.config
python verify.py
python -m unittest discover -s tests
python -m fastui_mcp.eks.classifier
```

On a fresh clone with no FastUI environment variables, the first command prints the following.

```text
Configuration file found: False
Application mode: demo
Scenario: infrastructure
Configuration validation successful.
```

**A missing configuration file is expected on first use.** The defaults are enough to run the demo.

| Check | What success looks like |
|---|---|
| MCP verification | Both scenarios appear. The unavailable tools are rejected and both infrastructure checks pass. |
| Collector tests | Three tests finish with `OK` using simulated Kubernetes objects. |
| Classifier | Eight `PASS` lines, including the fallback cases `UNCLASSIFIED` and `UNKNOWN`. |

The verifier deliberately calls tools that should be unavailable. A line such as `rollout_diff unavailable as expected` tells you that the infrastructure server refused an operation from the other scenario. The two processes started by the verifier exit when the checks finish.

## 3. Choose the incident to investigate

For the default infrastructure exercise you can leave everything as it is. To persist a different scenario, make a local copy of the [configuration template](../.config/.env.example). The `-n` option preserves an existing file.

```bash
cp -n .config/.env.example .config/.env
git check-ignore .config/.env
```

Git should print `.config/.env`. Edit that local file and leave the shared template untouched. Keep the AWS and Kubernetes fields empty for the demo.

```dotenv
FASTUI_MODE=demo
FASTUI_SCENARIO=infrastructure
```

| `FASTUI_SCENARIO` | Question to investigate | Tools the server registers |
|---|---|---|
| `infrastructure` | Why are only three of five pods ready in `demo-shop`? | `get_pod_health`, `get_warning_events` |
| `configuration` | Why does `demo-dev/orders` keep restarting after a rollout? | `pod_evidence`, `rollout_diff` |

FastUI reads settings when the process starts. A variable already set in that process takes precedence over the local file. For example, try a one-off override in your shell.

```bash
FASTUI_SCENARIO=configuration python -m fastui_mcp.config
python -m fastui_mcp.config
```

The first invocation selects `configuration` for that command alone. The second shows your usual settings. Neither changes an open Claude session. To switch the desktop demo, edit the local file and restart Claude Desktop. The verifier always tests both scenarios regardless of the one selected for the desktop.

## 4. Connect Claude Desktop on macOS

Claude Desktop starts the server itself. You can close the terminal after setup. The Python process reads the fixture locally, while the host may send tool results to the model provider. Use the synthetic scenarios for this exercise.

### Generate the entry for your checkout

With the virtual environment active and the terminal at the repository root, run the following snippet. It prints a JSON example using your actual paths and leaves the desktop settings unchanged.

```bash
python - <<'PY'
import json
import sys
from pathlib import Path

launcher = Path.cwd() / "server.py"
assert launcher.is_file(), "Run this from the FastUI-MCP repository root"
assert sys.prefix != sys.base_prefix, "Activate .venv-mcp first"
entry = {"command": sys.executable, "args": [str(launcher)]}
print(json.dumps({"mcpServers": {"fastui-mcp": entry}}, indent=2))
PY
```

### Register the server

1. Open Claude Desktop settings. In the layout used for this project, go to **Desktop app → Extensions → Local MCP servers → Edit config**. Some versions place **Edit Config** under **Developer**. See the [local server setup guide](https://modelcontextprotocol.io/quickstart/user).
2. If the file contains only an empty object, use the complete JSON printed above. If it already has an `mcpServers` object, merge only the `fastui-mcp` entry into it. Otherwise add `mcpServers` alongside the existing settings. Preserve unrelated entries.
3. Save the file. On macOS you can check its JSON syntax without printing its contents.

   ```bash
   python -m json.tool "$HOME/Library/Application Support/Claude/claude_desktop_config.json" > /dev/null
   ```

4. Quit Claude Desktop completely with **⌘ Q**, reopen it and look for **Running** beside `fastui-mcp`. If local servers are disabled by your organization, the terminal exercise still works.

### Check the first report

Start a fresh chat with only FastUI enabled for the exercise. With the infrastructure scenario selected, try this prompt.

> Investigate the application using the FastUI tools. Summarize the evidence in a table, distinguish observations from hypotheses and draft a Jira issue here in Markdown. Do not contact external systems or create a ticket.

Review the tool names before approving a call. A useful report should identify the snapshot as synthetic and distinguish four warning records from three affected resources. The snapshot is fixed, so the timestamp stays the same when you repeat the exercise. A reference to a missing `DB_HOST` belongs to the other scenario.

## 5. Optional local EKS configuration

Skip this section for the Claude demo. The [standalone collectors](../fastui_mcp/eks/) require a trusted EKS kubeconfig, AWS CLI access and authorization to list pods or events in the target namespace. Use the values provided by your project team. Keep credentials and session tokens out of the repository.

| Setting in `.config/.env` | What to provide |
|---|---|
| `AWS_PROFILE` | Local AWS CLI profile for the authorized account and role |
| `AWS_REGION` | Region of the selected cluster |
| `EKS_CLUSTER` | Cluster name as recorded in its ARN |
| `KUBECONFIG` | Path to one dedicated kubeconfig file |
| `KUBE_CONTEXT` | Context in that file referencing the EKS cluster ARN |
| `KUBE_NAMESPACE` | Namespace selected for the investigation |

Keep `FASTUI_MODE=demo` in the file. The commands below request live access for one Python process at a time. First authenticate with your approved SSO profile and verify the account, role and context. The AWS CLI does not load FastUI’s `.env` file, so supply the profile explicitly.

```bash
aws sso login --profile "<profile>"
aws sts get-caller-identity --profile "<profile>"
kubectl --kubeconfig "<absolute-kubeconfig-path>" --context "<context>" auth can-i list pods -n "<namespace>"
kubectl --kubeconfig "<absolute-kubeconfig-path>" --context "<context>" auth can-i list events -n "<namespace>"
```

Check which profile the kubeconfig credential command uses. The identity returned by the AWS CLI applies to the profile you supplied. The kubeconfig can select another profile. FastUI checks the region and cluster name in the context reference, but it does not verify the account ID.

```bash
FASTUI_MODE=live FASTUI_SCENARIO=infrastructure python -m fastui_mcp.eks.health
FASTUI_MODE=live FASTUI_SCENARIO=infrastructure python -m fastui_mcp.eks.events
```

The collectors print summaries in the terminal. Keep those results local unless their use elsewhere has been approved. The MCP server refuses to start in live mode.

## Troubleshooting

| Symptom | First check |
|---|---|
| Activation succeeds but Python still points to Homebrew | Check `sys.executable`. We saw this after renaming the checkout. Recreate the virtual environment in its final location and regenerate the desktop entry. |
| Python cannot import `fastui_mcp` | Run from the repository root using the module form, for example `python -m fastui_mcp.eks.events`. |
| The terminal passes but Claude shows the old tools | The verifier launches its own processes. Check the desktop entry for a different checkout or an environment override, then restart the host. |
| The server appears to hang after `python server.py` | A stdio server waits for a client. Stop it with Ctrl+C and run `python verify.py` for an automated check. |
| Claude reports a startup error | Open **View logs** for FastUI. Check the interpreter and launcher paths, then look for an invalid scenario or live mode in the effective settings. |
| An EKS command reports that access is disabled | Confirm that you intended to use a live collector. A demo process refuses to open a Kubernetes client. |
