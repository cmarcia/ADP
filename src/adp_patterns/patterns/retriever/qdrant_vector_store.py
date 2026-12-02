"""Qdrant REST API VectorStore adapter using Python stdlib urllib and asyncio.to_thread."""

import asyncio
import json
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from adp_patterns.core.errors import ADPError
from adp_patterns.patterns.retriever.models import (
    DocumentCategory,
    KnowledgeDocument,
    RetrievedDocument,
)

TransportCallable = Callable[[str, str, dict[str, Any] | None], tuple[int, dict[str, Any]]]


class QdrantVectorStore:
    """VectorStore adapter targeting a Qdrant REST server without third-party HTTP deps."""

    def __init__(
        self,
        base_url: str = "http://localhost:6333",
        collection_name: str = "adp_logistics_knowledge",
        *,
        timeout_seconds: float = 15.0,
        transport: TransportCallable | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._collection_name = collection_name
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    @property
    def backend_name(self) -> str:
        """Identifier for the Qdrant REST vector store backend."""
        return f"qdrant({self._base_url}/{self._collection_name})"

    def _point_id(self, doc_id: str) -> str:
        """Derive a deterministic UUIDv5 point ID for idempotent Qdrant upserts."""
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"adp:{self._collection_name}:{doc_id}"))

    def _default_transport(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None,
    ) -> tuple[int, dict[str, Any]]:
        url = f"{self._base_url}{path}"
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        req = urllib.request.Request(url=url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self._timeout_seconds) as resp:
                raw = resp.read().decode("utf-8")
                parsed = json.loads(raw) if raw else {}
                return resp.status, parsed
        except urllib.error.HTTPError as exc:
            raw_err = exc.read().decode("utf-8", errors="replace")
            try:
                parsed_err = json.loads(raw_err) if raw_err else {}
            except json.JSONDecodeError:
                parsed_err = {"raw": raw_err}
            return exc.code, parsed_err
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ADPError(f"Qdrant connection error at {url}: {exc}") from exc

    async def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        transport = self._transport or self._default_transport
        try:
            return await asyncio.to_thread(transport, method, path, payload)
        except ADPError:
            raise
        except Exception as exc:
            raise ADPError(f"Qdrant request failed ({method} {path}): {exc}") from exc

    async def ensure_collection(self, vector_size: int) -> None:
        """Ensure the target Qdrant collection exists with cosine distance."""
        status, body = await self._request("GET", f"/collections/{self._collection_name}")
        if status == 200:
            return
        if status != 404:
            raise ADPError(
                f"Qdrant collection check failed with HTTP {status}: {body}"
            )
        create_status, create_body = await self._request(
            "PUT",
            f"/collections/{self._collection_name}",
            payload={"vectors": {"size": vector_size, "distance": "Cosine"}},
        )
        if create_status not in (200, 201):
            raise ADPError(
                f"Qdrant collection creation failed with HTTP {create_status}: {create_body}"
            )

    async def upsert(
        self,
        documents: Sequence[KnowledgeDocument],
        embeddings: Sequence[Sequence[float]],
    ) -> int:
        """Ensure collection exists and idempotently upsert documents into Qdrant."""
        if len(documents) != len(embeddings):
            raise ValueError(
                f"Document count ({len(documents)}) must match embedding count ({len(embeddings)})."
            )
        if not documents:
            return 0

        vector_size = len(embeddings[0])
        await self.ensure_collection(vector_size=vector_size)

        points: list[dict[str, Any]] = []
        for doc, emb in zip(documents, embeddings, strict=True):
            points.append(
                {
                    "id": self._point_id(doc.doc_id),
                    "vector": [float(v) for v in emb],
                    "payload": {
                        "doc_id": doc.doc_id,
                        "title": doc.title,
                        "content": doc.content,
                        "category": doc.category.value,
                        "metadata": dict(doc.metadata),
                    },
                }
            )

        status, body = await self._request(
            "PUT",
            f"/collections/{self._collection_name}/points?wait=true",
            payload={"points": points},
        )
        if status not in (200, 201):
            raise ADPError(f"Qdrant upsert failed with HTTP {status}: {body}")
        return len(points)

    async def search(
        self,
        query_embedding: Sequence[float],
        *,
        top_k: int = 5,
        category_filter: DocumentCategory | None = None,
        metadata_filters: Mapping[str, str] | None = None,
    ) -> list[RetrievedDocument]:
        """Query Qdrant by cosine similarity with optional category and metadata filters."""
        if top_k < 1:
            return []

        must_conditions: list[dict[str, Any]] = []
        if category_filter is not None:
            must_conditions.append(
                {"key": "category", "match": {"value": category_filter.value}}
            )
        if metadata_filters:
            for key, value in sorted(metadata_filters.items()):
                must_conditions.append(
                    {"key": f"metadata.{key}", "match": {"value": value}}
                )

        query_payload: dict[str, Any] = {
            "query": [float(v) for v in query_embedding],
            "limit": top_k,
            "with_payload": True,
        }
        if must_conditions:
            query_payload["filter"] = {"must": must_conditions}

        status, body = await self._request(
            "POST",
            f"/collections/{self._collection_name}/points/query",
            payload=query_payload,
        )
        if status != 200:
            raise ADPError(f"Qdrant query failed with HTTP {status}: {body}")

        raw_result = body.get("result", {})
        raw_points = (
            raw_result.get("points", [])
            if isinstance(raw_result, dict)
            else raw_result
        )

        results: list[RetrievedDocument] = []
        for rank, point in enumerate(raw_points, start=1):
            payload = point.get("payload", {})
            doc = KnowledgeDocument(
                doc_id=payload["doc_id"],
                title=payload["title"],
                content=payload["content"],
                category=DocumentCategory(payload["category"]),
                metadata=dict(payload.get("metadata", {})),
            )
            results.append(
                RetrievedDocument(
                    document=doc,
                    score=float(point.get("score", 0.0)),
                    source="dense_qdrant",
                    rank=rank,
                )
            )
        return results
