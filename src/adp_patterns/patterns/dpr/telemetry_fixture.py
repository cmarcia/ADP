"""Realistic Sev-1 Cloud SRE outage telemetry fixture (INC-2026-0418)."""

from datetime import UTC, datetime

from adp_patterns.patterns.dpr.models import (
    IncidentTelemetryBundle,
    OutageAnalysisRequest,
    TelemetryEvent,
    TelemetryModality,
)


def _utc(hour: int, minute: int, second: int = 0) -> datetime:
    return datetime(2026, 4, 18, hour, minute, second, tzinfo=UTC)


def build_sample_outage_request() -> OutageAnalysisRequest:
    """Construct the INC-2026-0418 Sev-1 checkout outage analysis request."""
    events: tuple[TelemetryEvent, ...] = (
        # --- Window 0 (14:00Z - 14:15Z): Baseline, canary deploy, and pool leak onset ---
        TelemetryEvent(
            event_id="EVT-001",
            timestamp=_utc(14, 1, 10),
            modality=TelemetryModality.SERVICE_LOGS,
            service="api-gateway",
            severity="INFO",
            message="Steady-state checkout traffic 1,420 rps; HTTP 5xx rate 0.04%.",
            attributes={"region": "us-east-1", "route": "/v2/checkout"},
        ),
        TelemetryEvent(
            event_id="EVT-002",
            timestamp=_utc(14, 3, 0),
            modality=TelemetryModality.METRIC_SNAPSHOTS,
            service="pgbouncer-pool",
            severity="INFO",
            message="pgbouncer_active_connections=84/500 cl_waiting=0 idle_in_transaction=2.",
            attributes={"pool": "orders_tx", "max_client_conn": "500"},
        ),
        TelemetryEvent(
            event_id="EVT-003",
            timestamp=_utc(14, 6, 30),
            modality=TelemetryModality.KUBERNETES_EVENTS,
            service="checkout-svc",
            severity="INFO",
            message="Deployment canary rollout started for checkout-svc v4.18.2 (20% traffic).",
            attributes={"release": "v4.18.2", "commit": "9f3c2a1", "replicas": "12"},
        ),
        TelemetryEvent(
            event_id="EVT-004",
            timestamp=_utc(14, 9, 50),
            modality=TelemetryModality.DISTRIBUTED_TRACES,
            service="checkout-svc",
            severity="ERROR",
            message=(
                "Span checkout.reserve_order on canary checkout-svc v4.18.2 (commit=9f3c2a1) "
                "exited retry loop without closing async with db.transaction(), leaving "
                "PostgreSQL session idle in transaction."
            ),
            attributes={
                "trace_id": "tr-8841a0",
                "release": "v4.18.2",
                "commit": "9f3c2a1",
                "db_pool": "pgbouncer-pool",
            },
        ),
        TelemetryEvent(
            event_id="EVT-005",
            timestamp=_utc(14, 11, 15),
            modality=TelemetryModality.DISTRIBUTED_TRACES,
            service="checkout-svc",
            severity="CRITICAL",
            message=(
                "OpenTelemetry trace tr-8841a9 confirms checkout-svc v4.18.2 commit=9f3c2a1 "
                "leaking uncommitted PostgreSQL transactions into pgbouncer-pool "
                "(idle_in_transaction_duration_ms=48200, max_client_conn=500)."
            ),
            attributes={
                "trace_id": "tr-8841a9",
                "release": "v4.18.2",
                "commit": "9f3c2a1",
                "pool": "orders_tx",
            },
        ),
        TelemetryEvent(
            event_id="EVT-006",
            timestamp=_utc(14, 12, 40),
            modality=TelemetryModality.METRIC_SNAPSHOTS,
            service="pgbouncer-pool",
            severity="CRITICAL",
            message=(
                "pgbouncer_active_connections=500/500 (100% saturated) "
                "pgbouncer_pools_cl_waiting=312 idle_in_transaction=441."
            ),
            attributes={"pool": "orders_tx", "max_client_conn": "500"},
        ),
        TelemetryEvent(
            event_id="EVT-007",
            timestamp=_utc(14, 13, 30),
            modality=TelemetryModality.KUBERNETES_EVENTS,
            service="checkout-svc",
            severity="WARN",
            message="Readiness probe failed on 3 checkout-svc pods due to DB pool wait timeout.",
            attributes={"namespace": "commerce-prod", "reason": "Unhealthy"},
        ),
        TelemetryEvent(
            event_id="EVT-008",
            timestamp=_utc(14, 14, 20),
            modality=TelemetryModality.SERVICE_LOGS,
            service="checkout-svc",
            severity="ERROR",
            message=(
                "PoolTimeoutError: pgbouncer transaction pool exhausted (500/500 active); "
                "checkout requests queuing beyond 10s SLA."
            ),
            attributes={"release": "v4.18.2", "pool": "orders_tx"},
        ),
        # --- Window 1 (14:15Z - 14:30Z): Cascade into payment-svc, K8s thrash, 38% HTTP 503 ---
        TelemetryEvent(
            event_id="EVT-009",
            timestamp=_utc(14, 16, 10),
            modality=TelemetryModality.SERVICE_LOGS,
            service="payment-svc",
            severity="ERROR",
            message=(
                "gRPC DEADLINE_EXCEEDED calling checkout-svc.ConfirmOrder; "
                "client retry storm amplifying inbound QPS by 3.4x."
            ),
            attributes={"grpc_status": "DEADLINE_EXCEEDED", "retry_factor": "3.4"},
        ),
        TelemetryEvent(
            event_id="EVT-010",
            timestamp=_utc(14, 17, 45),
            modality=TelemetryModality.METRIC_SNAPSHOTS,
            service="api-gateway",
            severity="CRITICAL",
            message="HTTP 503 error rate surged to 38.2% on /v2/checkout; p99 latency 14,800ms.",
            attributes={"http_503_pct": "38.2", "p99_ms": "14800"},
        ),
        TelemetryEvent(
            event_id="EVT-011",
            timestamp=_utc(14, 19, 20),
            modality=TelemetryModality.KUBERNETES_EVENTS,
            service="checkout-svc",
            severity="ERROR",
            message=(
                "HorizontalPodAutoscaler scaled checkout-svc from 12 to 24 replicas; "
                "new pods immediately saturate remaining PgBouncer client slots."
            ),
            attributes={"hpa_old": "12", "hpa_new": "24"},
        ),
        TelemetryEvent(
            event_id="EVT-012",
            timestamp=_utc(14, 21, 5),
            modality=TelemetryModality.DISTRIBUTED_TRACES,
            service="payment-svc",
            severity="ERROR",
            message=(
                "Span payment.authorize timed out waiting on checkout-svc DB lock; "
                "upstream pg-orders-primary shows 468 idle-in-transaction backends."
            ),
            attributes={"trace_id": "tr-8849c2", "upstream": "pg-orders-primary"},
        ),
        TelemetryEvent(
            event_id="EVT-013",
            timestamp=_utc(14, 23, 15),
            modality=TelemetryModality.KUBERNETES_EVENTS,
            service="checkout-svc",
            severity="CRITICAL",
            message=(
                "Pod checkout-svc-7d9f8c-k2m1p entered CrashLoopBackOff after repeated "
                "liveness probe timeouts."
            ),
            attributes={"reason": "CrashLoopBackOff", "restarts": "5"},
        ),
        TelemetryEvent(
            event_id="EVT-014",
            timestamp=_utc(14, 25, 0),
            modality=TelemetryModality.METRIC_SNAPSHOTS,
            service="pg-orders-primary",
            severity="CRITICAL",
            message=(
                "pg_stat_activity idle_in_transaction=472; lock_wait_queue=189; "
                "CPU utilization nominal at 28% (bottleneck is connection pool exhaustion)."
            ),
            attributes={"cpu_pct": "28", "idle_in_tx": "472"},
        ),
        TelemetryEvent(
            event_id="EVT-015",
            timestamp=_utc(14, 27, 40),
            modality=TelemetryModality.SERVICE_LOGS,
            service="inventory-svc",
            severity="WARN",
            message=(
                "Stock reservation leases expiring due to upstream checkout-svc 503 responses; "
                "no local database saturation observed."
            ),
            attributes={"status": "degraded_upstream"},
        ),
        TelemetryEvent(
            event_id="EVT-016",
            timestamp=_utc(14, 28, 50),
            modality=TelemetryModality.DISTRIBUTED_TRACES,
            service="checkout-svc",
            severity="CRITICAL",
            message=(
                "Correlated trace sweep confirms 100% of leaked idle-in-transaction sessions "
                "originate exclusively from canary pods running checkout-svc v4.18.2 "
                "(commit=9f3c2a1)."
            ),
            attributes={"release": "v4.18.2", "commit": "9f3c2a1"},
        ),
        # --- Window 2 (14:30Z - 14:45Z): Rollback, session termination, and full recovery ---
        TelemetryEvent(
            event_id="EVT-017",
            timestamp=_utc(14, 31, 10),
            modality=TelemetryModality.SERVICE_LOGS,
            service="pgbouncer-pool",
            severity="WARN",
            message=(
                "SRE on-call identified canary commit=9f3c2a1 as pool leak source; "
                "preparing rollback to checkout-svc v4.18.1."
            ),
            attributes={"operator": "sre-oncall", "target_release": "v4.18.1"},
        ),
        TelemetryEvent(
            event_id="EVT-018",
            timestamp=_utc(14, 34, 0),
            modality=TelemetryModality.KUBERNETES_EVENTS,
            service="checkout-svc",
            severity="INFO",
            message=(
                "Canary rollback executed: checkout-svc rolled back from v4.18.2 (commit=9f3c2a1) "
                "to stable v4.18.1 across all replicas."
            ),
            attributes={"from_release": "v4.18.2", "to_release": "v4.18.1"},
        ),
        TelemetryEvent(
            event_id="EVT-019",
            timestamp=_utc(14, 35, 30),
            modality=TelemetryModality.SERVICE_LOGS,
            service="pg-orders-primary",
            severity="INFO",
            message=(
                "Executed pg_terminate_backend() on 460 stale idle-in-transaction sessions "
                "and set idle_in_transaction_session_timeout=15s."
            ),
            attributes={"terminated_sessions": "460"},
        ),
        TelemetryEvent(
            event_id="EVT-020",
            timestamp=_utc(14, 38, 0),
            modality=TelemetryModality.METRIC_SNAPSHOTS,
            service="pgbouncer-pool",
            severity="INFO",
            message=(
                "pgbouncer_active_connections dropped to 96/500; "
                "pgbouncer_pools_cl_waiting=0; idle_in_transaction=1."
            ),
            attributes={"pool": "orders_tx", "cl_waiting": "0"},
        ),
        TelemetryEvent(
            event_id="EVT-021",
            timestamp=_utc(14, 39, 45),
            modality=TelemetryModality.DISTRIBUTED_TRACES,
            service="payment-svc",
            severity="INFO",
            message=(
                "Trace latency normalized: checkout.reserve_order p95=42ms; "
                "payment.authorize gRPC error rate 0.02%."
            ),
            attributes={"p95_ms": "42", "grpc_error_pct": "0.02"},
        ),
        TelemetryEvent(
            event_id="EVT-022",
            timestamp=_utc(14, 41, 20),
            modality=TelemetryModality.KUBERNETES_EVENTS,
            service="checkout-svc",
            severity="INFO",
            message="All checkout-svc v4.18.1 pods Ready; CrashLoopBackOff cleared.",
            attributes={"release": "v4.18.1", "ready_replicas": "16"},
        ),
        TelemetryEvent(
            event_id="EVT-023",
            timestamp=_utc(14, 43, 0),
            modality=TelemetryModality.METRIC_SNAPSHOTS,
            service="api-gateway",
            severity="INFO",
            message="HTTP 503 rate returned to 0.05%; p99 latency 118ms across /v2/checkout.",
            attributes={"http_503_pct": "0.05", "p99_ms": "118"},
        ),
        TelemetryEvent(
            event_id="EVT-024",
            timestamp=_utc(14, 44, 30),
            modality=TelemetryModality.SERVICE_LOGS,
            service="api-gateway",
            severity="INFO",
            message="Incident INC-2026-0418 declared resolved after 10 minutes of green SLOs.",
            attributes={"incident_id": "INC-2026-0418", "status": "resolved"},
        ),
    )

    bundle = IncidentTelemetryBundle(
        incident_id="INC-2026-0418",
        title="Sev-1 Checkout Platform Outage - PgBouncer Transaction Pool Exhaustion",
        severity="SEV-1",
        started_at=_utc(14, 0, 0),
        resolved_at=_utc(14, 45, 0),
        affected_services=(
            "api-gateway",
            "checkout-svc",
            "payment-svc",
            "inventory-svc",
            "pgbouncer-pool",
            "pg-orders-primary",
        ),
        events=events,
    )

    return OutageAnalysisRequest(
        telemetry_bundle=bundle,
        forensic_query=(
            "Which exact deployment release version or commit leaked idle in transaction "
            "PostgreSQL connections and exhausted pgbouncer max_client_conn=500?"
        ),
        remediation_query=(
            "PgBouncer transaction pool exhaustion idle in transaction leak canary rollback "
            "and gRPC DEADLINE_EXCEEDED retry storm mitigation"
        ),
        forensic_top_k=3,
        runbook_top_k=3,
    )
