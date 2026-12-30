import json

from collections import Counter
from datetime import datetime, timezone
from kubernetes import client
from eks.connection import get_kubernetes_client, NAMESPACE
from eks.classifier import classify_event


def get_warning_events() -> dict:
    """
    Retrieve and aggregate Kubernetes warning events
    from the configured DEV application namespace.

    Return aggregated diagnostic information without
    exposing raw event messages or resource names.
    """

    with get_kubernetes_client() as connection:

        api = client.CoreV1Api(connection)

        events = api.list_namespaced_event(
            namespace=NAMESPACE,
            field_selector="type=Warning",
            _request_timeout=10
        ).items

        event_reasons = Counter()
        resource_types = Counter()
        occurrences = Counter()
        categories = Counter()
        affected_resources = set()

        for event in events:

            reason = event.reason or "Unknown"
            resource = event.involved_object
            kind = resource.kind or "Unknown"
            category = classify_event(event.message)

            event_reasons[reason] += 1
            resource_types[kind] += 1
            categories[category] += 1

            if event.series and event.series.count is not None:
                count = event.series.count
            else:
                count = event.count or 1

            occurrences[reason] += count

            if resource.uid:
                affected_resources.add(resource.uid)

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "namespace": NAMESPACE,
            "total_warning_records": len(events),
            "affected_resources": len(affected_resources),
            "resource_types": dict(resource_types),
            "event_reasons": dict(event_reasons),
            "reported_occurrences": dict(occurrences),
            "diagnostic_categories": dict(categories)
        }


if __name__ == "__main__":
    print(json.dumps(get_warning_events(), indent=4))
