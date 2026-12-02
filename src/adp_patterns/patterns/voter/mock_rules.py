"""Deterministic MockRule factory for Pattern 04: Voter (SOC Alert Triage)."""

import json

from adp_patterns.core.models import MockRule


def _to_json(payload: dict[str, object]) -> str:
    return json.dumps(payload, separators=(",", ":"))


def build_voter_mock_rules() -> tuple[MockRule, ...]:
    """Return deterministic MockRules for both high-consensus and split-vote SOC alerts."""
    alert_891_votes = (
        _to_json(
            {
                "severity": "critical",
                "recommended_action": "isolate_host",
                "rationale": (
                    "Correlated DNS tunneling to an uncategorized ASN, IAM credential dump, "
                    "and unsigned kernel module load indicate active exfiltration."
                ),
                "key_indicators": ["dns_beaconing", "unsigned_kernel_module", "iam_key_dump"],
            }
        ),
        _to_json(
            {
                "severity": "critical",
                "recommended_action": "isolate_host",
                "rationale": (
                    "Production billing database host exhibits active outbound data staging "
                    "and rootkit persistence; immediate host isolation is mandatory."
                ),
                "key_indicators": ["egress_4.2gb", "rootkit_drop", "prod_billing_db"],
            }
        ),
        _to_json(
            {
                "severity": "high",
                "recommended_action": "isolate_host",
                "rationale": (
                    "High-confidence host compromise with suspicious DNS egress and elevated "
                    "IAM activity; isolate host and revoke session tokens immediately."
                ),
                "key_indicators": ["dns_beaconing", "session_token_abuse"],
            }
        ),
        _to_json(
            {
                "severity": "critical",
                "recommended_action": "isolate_host",
                "rationale": (
                    "Multi-plane compromise confirmed across network, IAM, and kernel runtime "
                    "telemetry on a Tier-0 billing database node."
                ),
                "key_indicators": ["tier0_db_compromise", "kernel_rootkit", "c2_beacon"],
            }
        ),
        _to_json(
            {
                "severity": "critical",
                "recommended_action": "isolate_host",
                "rationale": (
                    "Sustained encrypted egress paired with unauthorized privileged IAM role "
                    "assumption and kernel tampering warrants immediate automated containment."
                ),
                "key_indicators": ["encrypted_egress", "priv_esc", "kernel_tampering"],
            }
        ),
    )

    alert_904_votes = (
        _to_json(
            {
                "severity": "high",
                "recommended_action": "revoke_credentials",
                "rationale": (
                    "Off-hours service-account API burst from an unfamiliar egress IP range "
                    "strongly resembles stolen token replay."
                ),
                "key_indicators": ["off_hours_api_burst", "unfamiliar_ip"],
            }
        ),
        _to_json(
            {
                "severity": "critical",
                "recommended_action": "revoke_credentials",
                "rationale": (
                    "Sudden 14x read-API spike on a production service account outside change "
                    "windows suggests automated credential harvesting."
                ),
                "key_indicators": ["api_spike_14x", "no_change_ticket"],
            }
        ),
        _to_json(
            {
                "severity": "medium",
                "recommended_action": "monitor",
                "rationale": (
                    "Traffic targets read-only analytics endpoints with valid mTLS headers; "
                    "could be an unannounced BI backfill job."
                ),
                "key_indicators": ["read_only_scope", "valid_mtls"],
            }
        ),
        _to_json(
            {
                "severity": "low",
                "recommended_action": "monitor",
                "rationale": (
                    "No malware, no host modification, and zero write operations detected; "
                    "likely benign scheduled ETL retry."
                ),
                "key_indicators": ["zero_write_ops", "clean_host_telemetry"],
            }
        ),
        _to_json(
            {
                "severity": "high",
                "recommended_action": "revoke_credentials",
                "rationale": (
                    "Identity anomaly without matching CI/CD deployment metadata creates "
                    "material credential compromise risk."
                ),
                "key_indicators": ["missing_cicd_correlation", "off_hours_iam"],
            }
        ),
    )

    return (
        # Scenario 1: ALERT-2026-0891 (High-Consensus CRITICAL Alert)
        MockRule(
            task_tag="soc_alert_triage",
            prompt_contains="ALERT-2026-0891",
            responses=alert_891_votes,
            cycle_responses=True,
        ),
        MockRule(
            task_tag="committee_network_judge",
            prompt_contains="ALERT-2026-0891",
            response_text=_to_json(
                {
                    "judge_name": "network_forensics_judge",
                    "domain": "network_forensics",
                    "risk_score": 94,
                    "confidence_notes": (
                        "Periodic 30-second DNS TXT beaconing plus 4.2 GB outbound transfer "
                        "to newly registered external ASN."
                    ),
                    "primary_signal": "DNS C2 beaconing and 4.2 GB anomalous egress",
                }
            ),
        ),
        MockRule(
            task_tag="committee_identity_judge",
            prompt_contains="ALERT-2026-0891",
            response_text=_to_json(
                {
                    "judge_name": "identity_access_judge",
                    "domain": "identity_access",
                    "risk_score": 89,
                    "confidence_notes": (
                        "Database instance role exported temporary STS credentials and "
                        "enumerated Secrets Manager vaults."
                    ),
                    "primary_signal": "Compromised IAM instance role credential exfiltration",
                }
            ),
        ),
        MockRule(
            task_tag="committee_cloud_runtime_judge",
            prompt_contains="ALERT-2026-0891",
            response_text=_to_json(
                {
                    "judge_name": "cloud_runtime_judge",
                    "domain": "cloud_runtime",
                    "risk_score": 92,
                    "confidence_notes": (
                        "Unsigned kernel module loaded alongside hidden reverse-shell binary "
                        "in /dev/shm."
                    ),
                    "primary_signal": "Unsigned kernel rootkit module loaded on production host",
                }
            ),
        ),
        MockRule(
            task_tag="divergent_attack_vector",
            prompt_contains="ALERT-2026-0891",
            response_text=_to_json(
                {
                    "specialist_name": "attack_vector_hunter",
                    "domain": "attack_vector",
                    "summary": (
                        "Active C2 reverse shell persistence (MITRE T1071.004 DNS tunneling, "
                        "T1014 Rootkit, T1552.005 Cloud Instance Metadata API)."
                    ),
                    "critical_flags": [
                        "MITRE T1014 Kernel Rootkit Persistence Detected",
                        "Active DNS C2 Channel Requires Sinkhole",
                    ],
                    "recommended_actions": [
                        "Capture volatile memory image before host isolation",
                        "Block C2 domain and ASN at egress firewall",
                    ],
                }
            ),
        ),
        MockRule(
            task_tag="divergent_blast_radius",
            prompt_contains="ALERT-2026-0891",
            response_text=_to_json(
                {
                    "specialist_name": "blast_radius_assessor",
                    "domain": "blast_radius",
                    "summary": (
                        "Primary EU billing database cluster affected; isolating node triggers "
                        "automatic standby failover with under 15 seconds checkout disruption."
                    ),
                    "critical_flags": [
                        "Tier-0 EU Customer Billing Cluster Exposed",
                    ],
                    "recommended_actions": [
                        "Promote clean standby replica prior to network quarantine",
                        "Block C2 domain and ASN at egress firewall",
                    ],
                }
            ),
        ),
        MockRule(
            task_tag="divergent_compliance",
            prompt_contains="ALERT-2026-0891",
            response_text=_to_json(
                {
                    "specialist_name": "compliance_notifier",
                    "domain": "regulatory_compliance",
                    "summary": (
                        "Confirmed outbound egress from EU customer billing records starts the "
                        "mandatory 72-hour GDPR Article 33 breach notification clock and "
                        "triggers SOC2 Type II incident logging."
                    ),
                    "critical_flags": [
                        "GDPR Article 33 72-Hour Breach Notification Clock Started",
                        "SOC2 Type II Security Incident Evidence Hold Required",
                    ],
                    "recommended_actions": [
                        "Notify Data Protection Officer within 2 hours",
                        "Preserve immutable forensic logs and disk snapshot under legal hold",
                    ],
                }
            ),
        ),
        # Scenario 2: ALERT-2026-0904 (Ambiguous Split-Vote Alert)
        MockRule(
            task_tag="soc_alert_triage",
            prompt_contains="ALERT-2026-0904",
            responses=alert_904_votes,
            cycle_responses=True,
        ),
        MockRule(
            task_tag="committee_network_judge",
            prompt_contains="ALERT-2026-0904",
            response_text=_to_json(
                {
                    "judge_name": "network_forensics_judge",
                    "domain": "network_forensics",
                    "risk_score": 38,
                    "confidence_notes": (
                        "TLS 1.3 handshake and payload sizes match standard JSON pagination; "
                        "no C2 beaconing or lateral scanning observed."
                    ),
                    "primary_signal": "Standard TLS API traffic without C2 signatures",
                }
            ),
        ),
        MockRule(
            task_tag="committee_identity_judge",
            prompt_contains="ALERT-2026-0904",
            response_text=_to_json(
                {
                    "judge_name": "identity_access_judge",
                    "domain": "identity_access",
                    "risk_score": 84,
                    "confidence_notes": (
                        "Service account invoked 14x baseline API rate at 03:12 UTC from a "
                        "newly provisioned cloud NAT IP with no linked deploy ticket."
                    ),
                    "primary_signal": "Unlinked off-hours IAM service-account API burst",
                }
            ),
        ),
        MockRule(
            task_tag="committee_cloud_runtime_judge",
            prompt_contains="ALERT-2026-0904",
            response_text=_to_json(
                {
                    "judge_name": "cloud_runtime_judge",
                    "domain": "cloud_runtime",
                    "risk_score": 61,
                    "confidence_notes": (
                        "No container escapes or process anomalies, but elevated memory usage "
                        "on analytics worker pods requires verification."
                    ),
                    "primary_signal": "Elevated analytics pod workload without host tampering",
                }
            ),
        ),
        MockRule(
            task_tag="divergent_attack_vector",
            prompt_contains="ALERT-2026-0904",
            response_text=_to_json(
                {
                    "specialist_name": "attack_vector_hunter",
                    "domain": "attack_vector",
                    "summary": (
                        "Ambiguous pattern consistent with either stolen IAM bearer token "
                        "replay (MITRE T1528) or an unannounced nightly data backfill."
                    ),
                    "critical_flags": [
                        "Unverified Off-Hours Service Account Token Replay Hypothesis",
                    ],
                    "recommended_actions": [
                        "Correlate source NAT IP with data engineering on-call schedule",
                        "Inspect API request User-Agent and token issuance timestamps",
                    ],
                }
            ),
        ),
        MockRule(
            task_tag="divergent_blast_radius",
            prompt_contains="ALERT-2026-0904",
            response_text=_to_json(
                {
                    "specialist_name": "blast_radius_assessor",
                    "domain": "blast_radius",
                    "summary": (
                        "Low immediate runtime blast radius; requests hit read-only reporting "
                        "views, and blind token revocation could halt morning financial ETL."
                    ),
                    "critical_flags": [
                        "Automated Revocation Risks Breaking Morning Finance ETL Pipeline",
                    ],
                    "recommended_actions": [
                        "Confirm job ownership with Data Platform lead before revoking key",
                    ],
                }
            ),
        ),
        MockRule(
            task_tag="divergent_compliance",
            prompt_contains="ALERT-2026-0904",
            response_text=_to_json(
                {
                    "specialist_name": "compliance_notifier",
                    "domain": "regulatory_compliance",
                    "summary": (
                        "No confirmed PII exfiltration yet, but SOC2 audit policy mandates "
                        "immutable CloudTrail retention until human triage closes the ticket."
                    ),
                    "critical_flags": [
                        "90-Day Immutable CloudTrail Audit Retention Required",
                    ],
                    "recommended_actions": [
                        "Snapshot CloudTrail and API Gateway logs for SOC2 audit trail",
                        "Correlate source NAT IP with data engineering on-call schedule",
                    ],
                }
            ),
        ),
    )
