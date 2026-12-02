"""Curated 8-document historical Cloud SRE runbook and postmortem precedent corpus."""

from adp_patterns.patterns.retriever.models import DocumentCategory, KnowledgeDocument


def build_sre_runbook_corpus() -> tuple[KnowledgeDocument, ...]:
    """Return 8 curated SRE runbooks indexed for RetrieverProcessRecompose."""
    return (
        KnowledgeDocument(
            doc_id="RB-PG-001",
            title="PgBouncer Transaction Pool Exhaustion & Idle-in-Transaction Leak Mitigation",
            category=DocumentCategory.RUNBOOK,
            metadata={"domain": "database", "component": "pgbouncer", "severity": "sev1"},
            content=(
                "Symptoms: pgbouncer_active_connections at 100% of max_client_conn, "
                "pgbouncer_pools_cl_waiting spiking above 100, PoolTimeoutError in service logs, "
                "and high idle_in_transaction counts in pg_stat_activity while primary DB CPU "
                "remains low. Immediate Mitigations: (1) Identify offending release via trace "
                "attributes and rollback immediately; (2) Terminate stale idle-in-transaction "
                "sessions using pg_terminate_backend() where state='idle in transaction' and "
                "age > 30s; (3) Enforce PostgreSQL idle_in_transaction_session_timeout=15s. "
                "Preventive Actions: Mandate context-manager transaction linting in CI, add "
                "per-service PgBouncer reserve pools, and alert when idle_in_transaction > 20 "
                "for 2 minutes. Rollback Triggers: Auto-abort canary if pgbouncer_pools_cl_waiting "
                "> 50 or idle_in_transaction > 30 for 60 seconds."
            ),
        ),
        KnowledgeDocument(
            doc_id="RB-REL-002",
            title="Automated Canary Rollback & Deployment Circuit Breaker SOP",
            category=DocumentCategory.RUNBOOK,
            metadata={"domain": "release", "component": "canary", "severity": "sev1"},
            content=(
                "Symptoms: Elevated error rates, latency regressions, or resource leaks isolated "
                "to a newly deployed canary revision. Immediate Mitigations: (1) Halt progressive "
                "traffic shifting immediately; (2) Execute automated rollback to last known good "
                "stable revision via Argo Rollouts / Helm rollback; (3) Freeze HPA scale-up "
                "during rollback to avoid multiplying faulty pods. Preventive Actions: Wire "
                "database connection-pool saturation and error-budget burn metrics directly into "
                "canary analysis gates; require soak testing under synthetic retry faults before "
                "production promotion. Rollback Triggers: HTTP 5xx > 1.0% for 2 consecutive "
                "minutes or DB pool utilization > 85% on canary pods."
            ),
        ),
        KnowledgeDocument(
            doc_id="RB-GRPC-003",
            title="Payment Service gRPC DEADLINE_EXCEEDED & Retry Storm Shedding",
            category=DocumentCategory.RUNBOOK,
            metadata={"domain": "rpc", "component": "payment-svc", "severity": "sev1"},
            content=(
                "Symptoms: Cascading gRPC DEADLINE_EXCEEDED errors between payment-svc and "
                "checkout-svc accompanied by 3x-5x QPS amplification from unbounded client "
                "retries. Immediate Mitigations: (1) Enable adaptive retry budgets (cap retries "
                "at 10% of active requests); (2) Engage client-side circuit breakers with "
                "exponential backoff and full jitter; (3) Shed non-critical background polling. "
                "Preventive Actions: Enforce global gRPC retry-budget policies in service mesh "
                "configuration and propagate end-to-end deadlines across all downstream RPC hops. "
                "Rollback Triggers: Trigger circuit-breaker open state when DEADLINE_EXCEEDED "
                "exceeds 5% over a 30-second sliding window."
            ),
        ),
        KnowledgeDocument(
            doc_id="RB-K8S-004",
            title="Kubernetes CrashLoopBackOff & Liveness Probe Cascade Prevention",
            category=DocumentCategory.RUNBOOK,
            metadata={"domain": "kubernetes", "component": "kubelet", "severity": "sev2"},
            content=(
                "Symptoms: Pods cycling through CrashLoopBackOff during upstream database stalls "
                "because liveness probes check downstream DB health instead of process health, "
                "while HPA scales out aggressively. Immediate Mitigations: (1) Pause HPA scaling "
                "on impacted deployments; (2) Separate readiness probes (DB connectivity) from "
                "liveness probes (process responsiveness). Preventive Actions: Prohibit external "
                "dependency checks inside Kubernetes livenessProbe definitions and configure "
                "HPA stabilizationWindowSeconds=300. Rollback Triggers: Pause rollout if > 10% "
                "of pods restart within 5 minutes."
            ),
        ),
        KnowledgeDocument(
            doc_id="RB-GW-005",
            title="API Gateway HTTP 503 Overload Protection & Brownout Mode",
            category=DocumentCategory.RUNBOOK,
            metadata={"domain": "edge", "component": "api-gateway", "severity": "sev1"},
            content=(
                "Symptoms: API Gateway HTTP 503 surge above 10% and p99 latency above 5 seconds "
                "on checkout routes. Immediate Mitigations: (1) Activate priority load shedding "
                "protecting in-flight payment completions; (2) Apply per-client token-bucket "
                "rate limits on non-checkout endpoints. Preventive Actions: Maintain pre-tested "
                "brownout feature flags and queue-depth-based admission control at the edge."
            ),
        ),
        KnowledgeDocument(
            doc_id="RB-PG-006",
            title="PostgreSQL Read-Replica Replication Lag & Vacuum Bloat Triage",
            category=DocumentCategory.RUNBOOK,
            metadata={"domain": "database", "component": "pg-replica", "severity": "sev2"},
            content=(
                "Symptoms: Read-replica WAL replay lag exceeding 30 seconds, stale read queries, "
                "and high autovacuum disk I/O contention. Immediate Mitigations: (1) Route "
                "strict-consistency reads to primary; (2) Throttle batch analytics jobs and tune "
                "autovacuum_vacuum_cost_limit. Preventive Actions: Partition high-churn tables "
                "and monitor pg_stat_replication lag continuously."
            ),
        ),
        KnowledgeDocument(
            doc_id="RB-NET-007",
            title="Service Mesh mTLS Certificate Rotation & Envoy Sidecar Partition Recovery",
            category=DocumentCategory.RUNBOOK,
            metadata={"domain": "networking", "component": "envoy", "severity": "sev1"},
            content=(
                "Symptoms: Sudden TLS handshake failures, Envoy 503 UC upstream reset errors, "
                "and cross-AZ east-west packet drops following CA certificate expiry. Immediate "
                "Mitigations: (1) Trigger emergency SDS secret refresh; (2) Restart control plane "
                "CA issuers and verify clock skew. Preventive Actions: Automate certificate "
                "expiry alerts at 30 days and test dual-root rotation quarterly."
            ),
        ),
        KnowledgeDocument(
            doc_id="RB-MEM-008",
            title="JVM & Python Worker OOMKill Heap Profiling Runbook",
            category=DocumentCategory.RUNBOOK,
            metadata={"domain": "runtime", "component": "worker", "severity": "sev2"},
            content=(
                "Symptoms: Container exit code 137 (OOMKilled) with monotonically climbing RSS "
                "memory graphs under normal traffic. Immediate Mitigations: (1) Capture heap "
                "snapshot before pod eviction; (2) Temporarily raise memory limits while rolling "
                "back leaking worker build. Preventive Actions: Add memory-growth regression "
                "benchmarks to CI and enforce bounded in-memory caches."
            ),
        ),
    )
