"""Deterministic offline MockRule factory for Pattern 06: DPR (Cloud SRE Outage)."""

import json

from adp_patterns.core.models import MockRule


def build_dpr_mock_rules() -> tuple[MockRule, ...]:
    """Build deterministic mock rules exercising all 4 DPR pipelines offline."""
    return (
        # --- Stage 2 Core DPR: FragmentAnalyzerElement (per modality) ---
        MockRule(
            task_tag="dpr_fragment_analysis",
            prompt_contains="Modality: distributed_traces",
            response_text=json.dumps(
                {
                    "fragment_id": "INC-2026-0418-distributed_traces",
                    "modality": "distributed_traces",
                    "window_label": "trace_window",
                    "anomalies": [
                        (
                            "Canary checkout-svc v4.18.2 (commit=9f3c2a1) exited retry path "
                            "without closing async with db.transaction(), leaking "
                            "idle-in-transaction sessions."
                        ),
                        "OpenTelemetry trace tr-8841a9 shows 48.2s uncommitted PgBouncer holds.",
                    ],
                    "timeline_highlights": [
                        "14:09:50Z: First leaked PostgreSQL transaction observed on v4.18.2.",
                        (
                            "14:11:15Z: Trace tr-8841a9 confirms PgBouncer pool saturation "
                            "from commit=9f3c2a1."
                        ),
                        "14:39:45Z: Checkout latency normalized to p95=42ms post-rollback.",
                    ],
                    "suspected_services": ["checkout-svc", "pgbouncer-pool", "pg-orders-primary"],
                    "root_cause_hypothesis": (
                        "Unclosed transaction context manager in checkout-svc v4.18.2 "
                        "(commit=9f3c2a1) exhausted PgBouncer connection pool."
                    ),
                    "confidence": 0.96,
                }
            ),
        ),
        MockRule(
            task_tag="dpr_fragment_analysis",
            prompt_contains="Modality: metric_snapshots",
            response_text=json.dumps(
                {
                    "fragment_id": "INC-2026-0418-metric_snapshots",
                    "modality": "metric_snapshots",
                    "window_label": "metric_window",
                    "anomalies": [
                        "pgbouncer_active_connections hit 500/500 (100%) with 312 waiting clients.",
                        "api-gateway HTTP 503 rate peaked at 38.2% with p99 latency 14,800ms.",
                        (
                            "pg-orders-primary CPU stayed nominal at 28% despite 472 "
                            "idle-in-tx sessions."
                        ),
                    ],
                    "timeline_highlights": [
                        "14:12:40Z: PgBouncer max_client_conn=500 fully exhausted.",
                        "14:17:45Z: API Gateway HTTP 503 spiked to 38.2%.",
                        "14:38:00Z: PgBouncer waiting queue returned to 0 after rollback.",
                    ],
                    "suspected_services": ["pgbouncer-pool", "pg-orders-primary", "api-gateway"],
                    "root_cause_hypothesis": (
                        "Database connection pool exhaustion caused by leaked idle-in-transaction "
                        "sessions rather than primary database compute saturation."
                    ),
                    "confidence": 0.93,
                }
            ),
        ),
        MockRule(
            task_tag="dpr_fragment_analysis",
            prompt_contains="Modality: service_logs",
            response_text=json.dumps(
                {
                    "fragment_id": "INC-2026-0418-service_logs",
                    "modality": "service_logs",
                    "window_label": "log_window",
                    "anomalies": [
                        (
                            "checkout-svc logged PoolTimeoutError on pgbouncer orders_tx "
                            "pool (500/500)."
                        ),
                        "payment-svc logged gRPC DEADLINE_EXCEEDED with 3.4x retry amplification.",
                    ],
                    "timeline_highlights": [
                        "14:14:20Z: checkout-svc PoolTimeoutError breached 10s SLA.",
                        "14:16:10Z: payment-svc gRPC retry storm amplified inbound load 3.4x.",
                        "14:35:30Z: Terminated 460 stale idle-in-transaction DB sessions.",
                    ],
                    "suspected_services": ["checkout-svc", "pgbouncer-pool", "payment-svc"],
                    "root_cause_hypothesis": (
                        "PgBouncer pool exhaustion in checkout-svc cascaded into payment-svc "
                        "gRPC DEADLINE_EXCEEDED retry storms."
                    ),
                    "confidence": 0.91,
                }
            ),
        ),
        MockRule(
            task_tag="dpr_fragment_analysis",
            prompt_contains="Modality: kubernetes_events",
            response_text=json.dumps(
                {
                    "fragment_id": "INC-2026-0418-kubernetes_events",
                    "modality": "kubernetes_events",
                    "window_label": "k8s_window",
                    "anomalies": [
                        (
                            "Canary rollout checkout-svc v4.18.2 (commit=9f3c2a1) preceded "
                            "readiness failures."
                        ),
                        (
                            "HPA scaled checkout-svc from 12 to 24 pods, compounding "
                            "PgBouncer contention."
                        ),
                        (
                            "Multiple checkout-svc pods entered CrashLoopBackOff due to "
                            "probe timeouts."
                        ),
                    ],
                    "timeline_highlights": [
                        "14:06:30Z: Canary rollout checkout-svc v4.18.2 started at 20% traffic.",
                        "14:19:20Z: HPA doubled checkout-svc replicas from 12 to 24.",
                        "14:34:00Z: Canary rollback to checkout-svc v4.18.1 completed.",
                    ],
                    "suspected_services": ["checkout-svc"],
                    "root_cause_hypothesis": (
                        "Canary release checkout-svc v4.18.2 triggered readiness failures, HPA "
                        "scale-out amplification, and CrashLoopBackOff restarts."
                    ),
                    "confidence": 0.85,
                }
            ),
        ),
        MockRule(
            task_tag="dpr_fragment_analysis",
            response_text=json.dumps(
                {
                    "fragment_id": "INC-2026-0418-generic",
                    "modality": "service_logs",
                    "window_label": "generic_window",
                    "anomalies": ["PgBouncer connection pool saturation detected."],
                    "timeline_highlights": ["14:12:40Z: Pool exhausted."],
                    "suspected_services": ["checkout-svc", "pgbouncer-pool"],
                    "root_cause_hypothesis": "Database connection pool exhaustion.",
                    "confidence": 0.88,
                }
            ),
        ),
        # --- Stage 3 Core DPR: PostmortemRecomposerElement (strict fragmentation concealment) ---
        MockRule(
            task_tag="dpr_postmortem_recompose",
            response_text=json.dumps(
                {
                    "incident_id": "INC-2026-0418",
                    "executive_summary": (
                        "On April 18, 2026 from 14:09Z to 14:43Z, the checkout platform suffered "
                        "a Sev-1 outage peaking at 38.2% HTTP 503 errors. Canary release "
                        "checkout-svc v4.18.2 (commit=9f3c2a1) introduced an unclosed transaction "
                        "retry path that leaked idle-in-transaction PostgreSQL sessions, "
                        "exhausting PgBouncer (500/500 connections) and cascading into "
                        "payment-svc gRPC timeouts and pod restarts until rollback to v4.18.1 "
                        "restored service."
                    ),
                    "primary_root_cause": (
                        "Canary deployment checkout-svc v4.18.2 (commit=9f3c2a1) exited an async "
                        "retry loop without closing its database transaction context manager, "
                        "leaking uncommitted sessions until pgbouncer-pool hit max_client_conn=500."
                    ),
                    "contributing_factors": [
                        (
                            "Missing PostgreSQL idle_in_transaction_session_timeout allowed "
                            "leaked sessions to occupy PgBouncer slots indefinitely."
                        ),
                        (
                            "Unbounded payment-svc gRPC retries amplified inbound QPS by 3.4x "
                            "during pool saturation."
                        ),
                        (
                            "Kubernetes HPA scaled checkout-svc from 12 to 24 pods while liveness "
                            "probes checked DB health, compounding pool contention and "
                            "CrashLoopBackOff."
                        ),
                    ],
                    "unified_timeline": [
                        (
                            "14:06:30Z - Canary rollout of checkout-svc v4.18.2 (commit=9f3c2a1) "
                            "started at 20% traffic."
                        ),
                        (
                            "14:09:50Z - Canary pods began leaking idle-in-transaction PostgreSQL "
                            "sessions on retry paths."
                        ),
                        (
                            "14:12:40Z - pgbouncer-pool reached 500/500 active connections with "
                            "312 waiting clients."
                        ),
                        (
                            "14:16:10Z - payment-svc experienced gRPC DEADLINE_EXCEEDED and 3.4x "
                            "retry storm amplification."
                        ),
                        "14:17:45Z - api-gateway HTTP 503 rate peaked at 38.2% (p99 14,800ms).",
                        (
                            "14:19:20Z - HPA scaled checkout-svc to 24 pods; CrashLoopBackOff "
                            "began at 14:23:15Z."
                        ),
                        (
                            "14:34:00Z - On-call rolled back checkout-svc from v4.18.2 to stable "
                            "v4.18.1."
                        ),
                        (
                            "14:35:30Z - Terminated 460 stale idle-in-transaction backends and "
                            "enabled 15s idle-in-transaction timeout."
                        ),
                        (
                            "14:38:00Z - PgBouncer waiting queue cleared to 0; HTTP 503 returned "
                            "to 0.05% by 14:43:00Z."
                        ),
                    ],
                    "affected_services": [
                        "api-gateway",
                        "checkout-svc",
                        "payment-svc",
                        "inventory-svc",
                        "pgbouncer-pool",
                        "pg-orders-primary",
                    ],
                    "customer_impact": (
                        "Up to 38.2% of checkout attempts returned HTTP 503 or timed out over a "
                        "26-minute degradation window (14:12Z-14:38Z)."
                    ),
                    "resolution_summary": (
                        "Rolled back checkout-svc canary v4.18.2 to v4.18.1, terminated 460 "
                        "leaked idle-in-transaction sessions on pg-orders-primary, and enforced "
                        "a 15-second idle_in_transaction_session_timeout."
                    ),
                    "confidence": 0.95,
                }
            ),
        ),
        # --- Pipeline 2: DecomposeVoter (RootCauseVoterElement) ---
        MockRule(
            task_tag="dpr_root_cause_vote",
            prompt_contains="Modality: kubernetes_events",
            response_text=json.dumps(
                {
                    "fragment_id": "k8s-vote",
                    "modality": "kubernetes_events",
                    "domain": "kubernetes_autoscaling_thrash",
                    "confidence": 0.72,
                    "supporting_evidence": (
                        "HPA doubled checkout-svc replicas from 12 to 24 while pods entered "
                        "CrashLoopBackOff after probe timeouts."
                    ),
                }
            ),
        ),
        MockRule(
            task_tag="dpr_root_cause_vote",
            prompt_contains="Modality: distributed_traces",
            response_text=json.dumps(
                {
                    "fragment_id": "trace-vote",
                    "modality": "distributed_traces",
                    "domain": "database_connection_pool",
                    "confidence": 0.97,
                    "supporting_evidence": (
                        "OpenTelemetry traces confirm checkout-svc v4.18.2 (commit=9f3c2a1) "
                        "leaked uncommitted PostgreSQL transactions exhausting pgbouncer-pool."
                    ),
                }
            ),
        ),
        MockRule(
            task_tag="dpr_root_cause_vote",
            prompt_contains="Modality: metric_snapshots",
            response_text=json.dumps(
                {
                    "fragment_id": "metric-vote",
                    "modality": "metric_snapshots",
                    "domain": "database_connection_pool",
                    "confidence": 0.94,
                    "supporting_evidence": (
                        "pgbouncer_active_connections hit 500/500 with 312 waiting clients and "
                        "472 idle-in-transaction backends while DB CPU stayed at 28%."
                    ),
                }
            ),
        ),
        MockRule(
            task_tag="dpr_root_cause_vote",
            response_text=json.dumps(
                {
                    "fragment_id": "log-vote",
                    "modality": "service_logs",
                    "domain": "database_connection_pool",
                    "confidence": 0.91,
                    "supporting_evidence": (
                        "PoolTimeoutError confirmed PgBouncer transaction pool exhaustion "
                        "(500/500)."
                    ),
                }
            ),
        ),
        # --- Pipeline 4: RetrieverProcessRecompose (RunbookAnalyzerElement) ---
        MockRule(
            task_tag="dpr_runbook_analysis",
            prompt_contains="Document ID: RB-PG-001",
            response_text=json.dumps(
                {
                    "doc_id": "RB-PG-001",
                    "runbook_title": (
                        "PgBouncer Transaction Pool Exhaustion & "
                        "Idle-in-Transaction Leak Mitigation"
                    ),
                    "matching_symptoms": [
                        "pgbouncer_active_connections at 100% of max_client_conn (500/500)",
                        "High idle_in_transaction sessions with nominal primary DB CPU",
                    ],
                    "immediate_mitigations": [
                        "Rollback offending canary release immediately.",
                        (
                            "Run pg_terminate_backend() on idle-in-transaction sessions "
                            "older than 30s."
                        ),
                        "Set idle_in_transaction_session_timeout=15s on pg-orders-primary.",
                    ],
                    "preventive_actions": [
                        "Enforce async transaction context-manager linting in CI.",
                        "Configure per-service PgBouncer reserve pools and idle-in-tx alerts.",
                    ],
                    "rollback_triggers": [
                        "Auto-abort canary if pgbouncer_pools_cl_waiting > 50 for 60s.",
                    ],
                }
            ),
        ),
        MockRule(
            task_tag="dpr_runbook_analysis",
            prompt_contains="Document ID: RB-REL-002",
            response_text=json.dumps(
                {
                    "doc_id": "RB-REL-002",
                    "runbook_title": "Automated Canary Rollback & Deployment Circuit Breaker SOP",
                    "matching_symptoms": [
                        "Resource leak and error spike isolated to canary revision v4.18.2",
                    ],
                    "immediate_mitigations": [
                        "Halt progressive canary traffic shift and execute rollback to v4.18.1.",
                        "Freeze HPA scale-up during rollback to avoid multiplying leaking pods.",
                    ],
                    "preventive_actions": [
                        "Wire PgBouncer saturation metrics into automated canary analysis gates.",
                        "Run synthetic retry-fault soak tests before production promotion.",
                    ],
                    "rollback_triggers": [
                        "Auto-rollback if HTTP 5xx > 1.0% for 2 minutes or DB pool > 85%.",
                    ],
                }
            ),
        ),
        MockRule(
            task_tag="dpr_runbook_analysis",
            prompt_contains="Document ID: RB-GRPC-003",
            response_text=json.dumps(
                {
                    "doc_id": "RB-GRPC-003",
                    "runbook_title": (
                        "Payment Service gRPC DEADLINE_EXCEEDED & Retry Storm Shedding"
                    ),
                    "matching_symptoms": [
                        "Cascading gRPC DEADLINE_EXCEEDED errors with 3.4x retry amplification",
                    ],
                    "immediate_mitigations": [
                        "Enable adaptive gRPC retry budgets capped at 10% of active requests.",
                        "Engage client-side circuit breakers with exponential backoff and jitter.",
                    ],
                    "preventive_actions": [
                        "Enforce mesh-wide gRPC retry budgets and end-to-end deadline propagation.",
                    ],
                    "rollback_triggers": [
                        "Open circuit breaker when DEADLINE_EXCEEDED > 5% over 30s.",
                    ],
                }
            ),
        ),
        MockRule(
            task_tag="dpr_runbook_analysis",
            response_text=json.dumps(
                {
                    "doc_id": "RB-K8S-004",
                    "runbook_title": (
                        "Kubernetes CrashLoopBackOff & Liveness Probe Cascade Prevention"
                    ),
                    "matching_symptoms": [
                        "Pods entering CrashLoopBackOff during downstream DB stalls",
                    ],
                    "immediate_mitigations": [
                        "Pause HPA scaling on impacted deployments during DB pool exhaustion.",
                    ],
                    "preventive_actions": [
                        (
                            "Remove external DB health checks from Kubernetes livenessProbe "
                            "definitions."
                        ),
                        "Configure HPA stabilizationWindowSeconds=300.",
                    ],
                    "rollback_triggers": [
                        "Pause rollout if > 10% of pods restart within 5 minutes.",
                    ],
                }
            ),
        ),
        # --- Pipeline 4 Recomposer: RemediationRecomposerElement ---
        MockRule(
            task_tag="dpr_remediation_recompose",
            response_text=json.dumps(
                {
                    "summary": (
                        "Unified runbook-grounded remediation plan addressing PgBouncer "
                        "transaction pool exhaustion, canary deployment gating, gRPC retry "
                        "amplification, and Kubernetes probe isolation."
                    ),
                    "immediate_actions": [
                        (
                            "Rollback checkout-svc canary v4.18.2 (commit=9f3c2a1) to stable "
                            "v4.18.1 and freeze HPA scale-up during rollback."
                        ),
                        (
                            "Terminate stale idle-in-transaction PostgreSQL sessions (>30s) via "
                            "pg_terminate_backend() and enforce "
                            "idle_in_transaction_session_timeout=15s."
                        ),
                        (
                            "Enable 10% adaptive gRPC retry budgets and circuit breakers "
                            "on payment-svc."
                        ),
                    ],
                    "preventive_actions": [
                        (
                            "Add CI static analysis enforcing closed async DB transaction "
                            "context managers on all retry paths."
                        ),
                        (
                            "Wire pgbouncer_pools_cl_waiting and idle_in_transaction metrics "
                            "into automated canary promotion gates."
                        ),
                        (
                            "Enforce service-mesh gRPC retry budgets and decouple Kubernetes "
                            "livenessProbe from external database availability."
                        ),
                    ],
                    "rollback_triggers": [
                        (
                            "Auto-abort canary if pgbouncer_pools_cl_waiting > 50 or "
                            "idle_in_transaction > 30 for 60 seconds."
                        ),
                        "Auto-rollback if checkout HTTP 5xx > 1.0% for 2 consecutive minutes.",
                        (
                            "Open payment-svc circuit breaker when gRPC DEADLINE_EXCEEDED "
                            "> 5% over 30s."
                        ),
                    ],
                    "cited_runbook_ids": ["RB-PG-001", "RB-REL-002", "RB-GRPC-003"],
                }
            ),
        ),
    )
