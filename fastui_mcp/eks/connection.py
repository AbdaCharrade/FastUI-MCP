# Importing required modules
import fastui_mcp.config as settings
from kubernetes import client
from kubernetes import config as kube_config
from pathlib import Path

NAMESPACE = settings.KUBE_NAMESPACE


# Check the target before connecting.
def get_kubernetes_client() -> client.ApiClient:
    """
    Opening the configured Kubernetes context in live mode.

    :return: A Kubernetes API client.
    """

    if settings.FASTUI_MODE != "live":
        raise RuntimeError("EKS access is disabled in demo mode")

    path = Path(settings.KUBECONFIG).expanduser()

    if not path.is_file():
        raise FileNotFoundError(f"Kubeconfig not found: {path}")

    contexts, _ = kube_config.list_kube_config_contexts(config_file=str(path))

    clusters = {c["name"]: c["context"]["cluster"] for c in contexts}

    arn = clusters.get(settings.KUBE_CONTEXT, "").split(":")

    if (
        len(arn) != 6
        or arn[:3] != ["arn", "aws", "eks"]
        or arn[3] != settings.AWS_REGION
        or arn[5] != f"cluster/{settings.EKS_CLUSTER}"
    ):
        raise ValueError("Unexpected EKS context, cluster or region")

    return kube_config.new_client_from_config(
        config_file=str(path),
        context=settings.KUBE_CONTEXT,
        persist_config=False,
    )
