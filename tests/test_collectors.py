# Importing required modules
import unittest
from fastui_mcp.eks import connection, events, health
from types import SimpleNamespace as Record
from unittest.mock import patch


class CollectorTests(unittest.TestCase):
    # Check that demo mode stops before loading credentials.
    def test_demo_guard(self):
        """
        Checking that demo mode blocks Kubernetes clients.

        :return: None
        """
        with patch.object(connection.settings, "FASTUI_MODE", "demo"):
            with self.assertRaisesRegex(RuntimeError, "disabled"):
                connection.get_kubernetes_client()

    # Count one resource even when it emits several warnings.
    def test_warning_counts(self):
        """
        Checking record totals, resource deduplication and message filtering.

        :return: None
        """
        pod = Record(uid="a", kind="Pod")
        rows = [
            Record(
                reason="Failed",
                involved_object=pod,
                message="Failed to pull image PRIVATE: not found",
                count=3,
                series=None,
            ),
            Record(
                reason="Failed", involved_object=pod, message=None, count=1, series=Record(count=5)
            ),
        ]
        with (
            patch.object(events, "get_kubernetes_client"),
            patch.object(events.client, "CoreV1Api") as api,
        ):
            api.return_value.list_namespaced_event.return_value.items = rows
            report = events.get_warning_events()
        self.assertEqual(report["event_records_by_resource_type"], {"Pod": 2})
        self.assertEqual(report["distinct_affected_resources_by_type"], {"Pod": 1})
        self.assertEqual(report["distinct_affected_resources"], 1)
        self.assertEqual(report["reported_occurrences"], {"Failed": 8})
        self.assertNotIn("PRIVATE", str(report))

    # Keep container counts separate from pod readiness.
    def test_pod_counts(self):
        """
        Counting two waiting containers in a single pending pod.

        :return: None
        """
        waiting = Record(state=Record(waiting=Record(reason="ImagePullBackOff")))
        rows = [
            Record(
                status=Record(
                    phase="Pending", conditions=None, container_statuses=[waiting, waiting]
                )
            ),
            Record(
                status=Record(
                    phase="Running",
                    conditions=[Record(type="Ready", status="True")],
                    container_statuses=None,
                )
            ),
        ]
        with (
            patch.object(health, "get_kubernetes_client"),
            patch.object(health.client, "CoreV1Api") as api,
        ):
            api.return_value.list_namespaced_pod.return_value.items = rows
            report = health.get_pod_health()
        self.assertEqual(report["not_ready_pods"], 1)
        self.assertEqual(report["waiting_reasons"], {"ImagePullBackOff": 2})
