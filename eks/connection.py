# Importing required modules
from pathlib import Path
from kubernetes import client, config

KUBECONFIG_PATH = Path.home() / ".kube" / "fastui-mcp-dev"
KUBE_CONTEXT = "fastui-dev"
NAMESPACE = "myfinance-connector"


def get_kubernetes_client() -> client.ApiClient:
    """
    Creating a Kubernetes API client for the SLFIN DEV environment
    using the dedicated local kubeconfig

    :return: Kubernetes client
    """

    if not KUBECONFIG_PATH.is_file():
        raise FileNotFoundError(f"Kubeconfig not found: {KUBECONFIG_PATH}")

    return config.new_client_from_config(
        config_file=str(KUBECONFIG_PATH),
        context=KUBE_CONTEXT,
        persist_config=False
    )
