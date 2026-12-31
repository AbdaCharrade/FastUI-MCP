# Importing required modules
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fastui_mcp.eks.classifier import classify_event
from fastui_mcp.eks.connection import NAMESPACE, get_kubernetes_client
from kubernetes import client


# Count warnings by resource and reason.
def get_warning_events() -> dict:
    """
    Aggregating namespace warnings without returning message text.

    :return: Record counts, distinct resources and occurrences.
    """

    with get_kubernetes_client() as connection:
        api = client.CoreV1Api(connection)

        events = api.list_namespaced_event(
            namespace=NAMESPACE, field_selector="type=Warning", _request_timeout=10
        ).items

        event_reasons = Counter()
        resource_types = Counter()
        occurrences = Counter()
        categories = Counter()
        affected_resources = set()
        uids_by_kind = defaultdict(set)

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
                uids_by_kind[kind].add(resource.uid)

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "namespace": NAMESPACE,
            "total_warning_records": len(events),
            "distinct_affected_resources": len(affected_resources),
            "distinct_affected_resources_by_type": {
                kind: len(ids) for kind, ids in uids_by_kind.items()
            },
            "event_records_by_resource_type": dict(resource_types),
            "event_reasons": dict(event_reasons),
            "reported_occurrences": dict(occurrences),
            "diagnostic_categories": dict(categories),
        }


if __name__ == "__main__":
    print(json.dumps(get_warning_events(), indent=4))
