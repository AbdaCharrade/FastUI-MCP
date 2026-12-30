def classify_event(message: str | None) -> str:
    """
    Classify Kubernetes event messages locally.

    Return only predefined diagnostic categories.
    Never return the original event message.
    """

    if not message:
        return "UNKNOWN"

    message = message.lower()

    # Container image failures
    if "image" in message and "pull" in message:

        if "unauthorized" in message or "access denied" in message:
            return "IMAGE_ACCESS_DENIED"

        if "no basic auth credentials" in message:
            return "IMAGE_AUTHENTICATION_ERROR"

        if "not found" in message or "manifest unknown" in message:
            return "IMAGE_NOT_FOUND"

        if "timeout" in message:
            return "IMAGE_PULL_TIMEOUT"

        return "IMAGE_PULL_FAILED"

    # Resource metrics
    if "no metrics" in message:
        return "METRICS_UNAVAILABLE"

    if "missing request for cpu" in message:
        return "CPU_REQUEST_MISSING"

    # Scheduling failures
    if "insufficient cpu" in message:
        return "INSUFFICIENT_CPU"

    if "insufficient memory" in message:
        return "INSUFFICIENT_MEMORY"

    # Container health checks
    if "readiness probe failed" in message:
        return "READINESS_PROBE_FAILED"

    if "liveness probe failed" in message:
        return "LIVENESS_PROBE_FAILED"

    return "UNCLASSIFIED"

if __name__ == "__main__":

    test_cases = [
        (
            "Failed to pull image orders:latest: not found",
            "IMAGE_NOT_FOUND"
        ),
        (
            "Failed to pull image orders:latest: unauthorized",
            "IMAGE_ACCESS_DENIED"
        ),
        (
            "Failed to pull image: connection timeout",
            "IMAGE_PULL_TIMEOUT"
        ),
        (
            "Failed to get CPU utilization: no metrics returned",
            "METRICS_UNAVAILABLE"
        ),
        (
            "Insufficient memory",
            "INSUFFICIENT_MEMORY"
        ),
        (
            "Readiness probe failed",
            "READINESS_PROBE_FAILED"
        ),
        (
            "Unexpected internal application error",
            "UNCLASSIFIED"
        ),
        (
            None,
            "UNKNOWN"
        )
    ]

    for message, expected in test_cases:

        result = classify_event(message)

        assert result == expected, (
            f"Expected {expected}, received {result}"
        )

        print(f"PASS: {result}")