# Importing required modules
import json
from collections import Counter
from datetime import datetime, timezone
from kubernetes import client
from eks.connection import get_kubernetes_client, NAMESPACE


# Get pod health
def get_pod_health() -> dict:
    """
    Retrieving aggregated pod health information from the configured DEV application namespace

    :return: Dictionary with health information
    """

    with get_kubernetes_client() as connection:
        api = client.CoreV1Api(connection)
        pods = api.list_namespaced_pod(
            namespace=NAMESPACE,
            _request_timeout=10
        ).items

        pod_phases = Counter()
        waiting_reasons = Counter()
        ready_pods = 0

        for pod in pods:
            pod_phases[pod.status.phase or "Unknown"] += 1

            for condition in pod.status.conditions or []:
                if condition.type == "Ready" and condition.status == "True":
                    ready_pods += 1
                    break

            for container in pod.status.container_statuses or []:
                if container.state and container.state.waiting:
                    reason = container.state.waiting.reason
                    waiting_reasons[reason or "Unknown"] += 1

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "namespace": NAMESPACE,
            "total_pods": len(pods),
            "ready_pods": ready_pods,
            "not_ready_pods": len(pods) - ready_pods,
            "pod_phases": dict(pod_phases),
            "waiting_reasons": dict(waiting_reasons),
        }


if __name__ == "__main__":
    print(json.dumps(obj=get_pod_health(), indent=4))
