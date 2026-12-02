"""Deterministic offline semantic-feature and n-gram hashed embedder."""

import hashlib
import math
import re
from collections.abc import Sequence

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:[.\-/][a-z0-9]+)*")
_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "do",
        "for",
        "from",
        "i",
        "in",
        "is",
        "it",
        "my",
        "of",
        "on",
        "or",
        "the",
        "to",
        "with",
    }
)
_CONCEPT_CLUSTERS: tuple[tuple[str, frozenset[str]], ...] = (
    (
        "concept:cold_chain_pharma",
        frozenset(
            {
                "cold",
                "chain",
                "cold-chain",
                "pharma",
                "pharmaceutical",
                "pharmaceuticals",
                "biologics",
                "vaccine",
                "vaccines",
                "insulin",
                "gdp",
                "temperature",
                "thermal",
                "refrigerated",
                "reefer",
                "3004.90",
                "excursion",
            }
        ),
    ),
    (
        "concept:lithium_hazmat",
        frozenset(
            {
                "lithium",
                "lithium-ion",
                "battery",
                "batteries",
                "cells",
                "hazmat",
                "dangerous",
                "imdg",
                "iata",
                "un3480",
                "un3481",
                "8507.60",
                "8507.20",
                "segregation",
                "pi965",
            }
        ),
    ),
    (
        "concept:rotterdam_europe_port",
        frozenset(
            {
                "rotterdam",
                "holland",
                "netherlands",
                "nlrtm",
                "europort",
                "maasvlakte",
                "european",
                "berth",
                "congestion",
                "backlog",
            }
        ),
    ),
    (
        "concept:la_long_beach_demurrage",
        frozenset(
            {
                "uslax",
                "uslgb",
                "angeles",
                "beach",
                "san",
                "pedro",
                "demurrage",
                "detention",
                "rolled",
                "rollover",
                "free",
                "time",
                "osra",
                "fmc",
                "tariff",
                "box",
                "container",
            }
        ),
    ),
    (
        "concept:suez_red_sea_reroute",
        frozenset(
            {
                "suez",
                "red",
                "sea",
                "egpsd",
                "cape",
                "hope",
                "rerouting",
                "reroute",
                "transit",
                "diversion",
            }
        ),
    ),
    (
        "concept:incoterms_cif_risk",
        frozenset(
            {
                "cif",
                "ddp",
                "fob",
                "incoterms",
                "insurance",
                "risk",
                "transfer",
                "seller",
                "buyer",
                "freight",
            }
        ),
    ),
    (
        "concept:customs_tariff_duty",
        frozenset(
            {
                "hs",
                "tariff",
                "duty",
                "customs",
                "classification",
                "section",
                "301",
                "surcharge",
                "cbam",
                "isf",
                "filing",
            }
        ),
    ),
)


class HashSemanticEmbedder:
    """Deterministic zero-dependency embedder combining domain concepts and hashed n-grams."""

    def __init__(self, dimensions: int = 256) -> None:
        if dimensions < 16:
            raise ValueError("HashSemanticEmbedder requires dimensions >= 16.")
        self._dimensions = dimensions

    @property
    def dimensions(self) -> int:
        """Dimensionality of emitted unit-normalized vectors."""
        return self._dimensions

    def _hash_feature(self, feature: str) -> tuple[int, float]:
        digest = hashlib.sha256(feature.encode("utf-8")).digest()
        bucket = int.from_bytes(digest[:4], "big") % self._dimensions
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        return bucket, sign

    def _embed_single(self, text: str) -> list[float]:
        vector = [0.0] * self._dimensions
        tokens = [
            tok for tok in _TOKEN_PATTERN.findall(text.lower()) if tok not in _STOPWORDS
        ]
        token_set = set(tokens)

        for concept_key, keywords in _CONCEPT_CLUSTERS:
            overlap = len(token_set & keywords)
            if overlap > 0:
                weight = 2.5 * math.log1p(overlap)
                bucket, sign = self._hash_feature(concept_key)
                vector[bucket] += sign * weight

        for token in tokens:
            bucket, sign = self._hash_feature(f"tok:{token}")
            vector[bucket] += sign * 1.0

            if len(token) >= 4:
                for idx in range(len(token) - 2):
                    trigram = token[idx : idx + 3]
                    tri_bucket, tri_sign = self._hash_feature(f"tri:{trigram}")
                    vector[tri_bucket] += tri_sign * 0.25

        norm = math.sqrt(sum(val * val for val in vector))
        if norm == 0.0:
            return vector
        return [val / norm for val in vector]

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Deterministically embed a batch of documents."""
        return [self._embed_single(text) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        """Deterministically embed a single query."""
        return self._embed_single(text)

    async def aclose(self) -> None:
        """No-op resource close for interface parity with remote embedders."""
        return None
