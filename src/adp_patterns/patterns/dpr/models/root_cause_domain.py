"""Root-cause domain taxonomy for distributed microservices incident consensus."""

from enum import StrEnum


class RootCauseDomain(StrEnum):
    """Canonical failure domains voted on by fragment-level SRE analysts."""

    DATABASE_CONNECTION_POOL = "database_connection_pool"
    APPLICATION_MEMORY_LEAK = "application_memory_leak"
    NETWORK_MESH_PARTITION = "network_mesh_partition"
    DOWNSTREAM_PAYMENT_GATEWAY = "downstream_payment_gateway"
    KUBERNETES_AUTOSCALING_THRASH = "kubernetes_autoscaling_thrash"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
