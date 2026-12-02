"""Pure similarity and Reciprocal Rank Fusion (RRF) functions for Retriever."""

import math
from collections.abc import Sequence

from adp_patterns.patterns.retriever.models import KnowledgeDocument, RetrievedDocument


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute exact cosine similarity between two equal-length vectors."""
    if len(vec_a) != len(vec_b):
        raise ValueError(
            f"Vector dimension mismatch: {len(vec_a)} != {len(vec_b)}."
        )
    if not vec_a:
        return 0.0

    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[RetrievedDocument]],
    *,
    k: int = 60,
    top_k: int | None = None,
    source_label: str = "hybrid_rrf",
) -> list[RetrievedDocument]:
    """Fuse multiple ranked retrieval lists using Reciprocal Rank Fusion (RRF).

    Score formula: RRF(d) = sum_{r in R} 1 / (k + rank_r(d)), where rank_r(d) is
    1-based. Ties break deterministically by ascending doc_id.
    """
    if k <= 0:
        raise ValueError("RRF smoothing constant k must be positive.")

    scores: dict[str, float] = {}
    documents: dict[str, KnowledgeDocument] = {}

    for ranked_list in ranked_lists:
        seen_in_list: set[str] = set()
        for position, item in enumerate(ranked_list, start=1):
            doc_id = item.document.doc_id
            if doc_id in seen_in_list:
                continue
            seen_in_list.add(doc_id)
            documents[doc_id] = item.document
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + position)

    ordered = sorted(
        scores.items(),
        key=lambda entry: (-entry[1], entry[0]),
    )
    if top_k is not None:
        ordered = ordered[:top_k]

    return [
        RetrievedDocument(
            document=documents[doc_id],
            score=score,
            source=source_label,
            rank=rank,
        )
        for rank, (doc_id, score) in enumerate(ordered, start=1)
    ]
