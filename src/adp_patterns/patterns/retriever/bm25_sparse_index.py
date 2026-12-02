"""Pure-Python Okapi BM25 sparse lexical index preserving exact logistics codes."""

import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence

from adp_patterns.patterns.retriever.models import (
    DocumentCategory,
    KnowledgeDocument,
    RetrievedDocument,
)

_BM25_TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:[.\-/][a-z0-9]+)*")


class BM25SparseIndex:
    """In-memory Okapi BM25 index preserving alphanumeric and dotted regulatory codes."""

    def __init__(self, *, k1: float = 1.5, b: float = 0.75) -> None:
        if k1 <= 0.0:
            raise ValueError("BM25 parameter k1 must be positive.")
        if not 0.0 <= b <= 1.0:
            raise ValueError("BM25 parameter b must be in [0.0, 1.0].")
        self._k1 = k1
        self._b = b
        self._documents: dict[str, KnowledgeDocument] = {}
        self._term_freqs: dict[str, Counter[str]] = {}
        self._doc_lengths: dict[str, int] = {}
        self._doc_freqs: Counter[str] = Counter()
        self._avg_doc_length: float = 0.0

    @staticmethod
    def tokenize(text: str) -> list[str]:
        """Tokenize text while preserving dotted HS codes and UN/port identifiers."""
        return _BM25_TOKEN_PATTERN.findall(text.lower())

    @property
    def document_count(self) -> int:
        """Number of unique documents currently indexed."""
        return len(self._documents)

    def index_documents(self, documents: Sequence[KnowledgeDocument]) -> int:
        """Idempotently add or update documents and refresh corpus IDF statistics."""
        for doc in documents:
            tokens = self.tokenize(doc.to_index_text())
            self._documents[doc.doc_id] = doc
            self._term_freqs[doc.doc_id] = Counter(tokens)
            self._doc_lengths[doc.doc_id] = len(tokens)

        self._doc_freqs = Counter()
        for tf in self._term_freqs.values():
            for term in tf:
                self._doc_freqs[term] += 1

        total_length = sum(self._doc_lengths.values())
        self._avg_doc_length = (
            total_length / len(self._documents) if self._documents else 0.0
        )
        return len(documents)

    def _idf(self, term: str) -> float:
        n_docs = len(self._documents)
        df = self._doc_freqs.get(term, 0)
        return math.log(((n_docs - df + 0.5) / (df + 0.5)) + 1.0)

    def search(
        self,
        query_text: str,
        *,
        top_k: int = 5,
        category_filter: DocumentCategory | None = None,
        metadata_filters: Mapping[str, str] | None = None,
    ) -> list[RetrievedDocument]:
        """Score documents using Okapi BM25 with optional category and metadata filters."""
        if top_k < 1 or not self._documents:
            return []

        query_terms = self.tokenize(query_text)
        if not query_terms:
            return []

        avgdl = self._avg_doc_length or 1.0
        scored: list[tuple[float, KnowledgeDocument]] = []

        for doc_id, doc in self._documents.items():
            if category_filter is not None and doc.category != category_filter:
                continue
            if metadata_filters and any(
                doc.metadata.get(key) != value for key, value in metadata_filters.items()
            ):
                continue

            tf_map = self._term_freqs[doc_id]
            doc_len = self._doc_lengths[doc_id]
            score = 0.0
            for term in query_terms:
                tf = tf_map.get(term, 0)
                if tf == 0:
                    continue
                idf = self._idf(term)
                denom = tf + self._k1 * (1.0 - self._b + self._b * (doc_len / avgdl))
                score += idf * ((tf * (self._k1 + 1.0)) / denom)

            if score > 0.0:
                scored.append((score, doc))

        scored.sort(key=lambda item: (-item[0], item[1].doc_id))
        return [
            RetrievedDocument(
                document=doc,
                score=score,
                source="sparse_bm25",
                rank=rank,
            )
            for rank, (score, doc) in enumerate(scored[:top_k], start=1)
        ]
