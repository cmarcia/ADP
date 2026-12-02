"""Telemetry modality enumeration for Cloud SRE observability streams."""

from enum import StrEnum


class TelemetryModality(StrEnum):
    """Distinct observability signal categories partitioned by TelemetryDecomposer."""

    SERVICE_LOGS = "service_logs"
    METRIC_SNAPSHOTS = "metric_snapshots"
    KUBERNETES_EVENTS = "kubernetes_events"
    DISTRIBUTED_TRACES = "distributed_traces"
