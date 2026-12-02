# Pattern 05: The Retriever Pattern — Returning More Relevant Results

*Based on Chapter 7 of Agent Design Patterns (Peter Belcak, Manning MEAP v2) — demonstrated with an original Global Logistics & Supply Chain scenario.*

---

## 1. The Problem: The Scaling Wall of Context

Large Language Models have finite context windows, and even on million-token models, blindly stuffing an entire corporate knowledge base into every prompt fails along four operational dimensions:

Consider a **Global Logistics & Supply Chain Advisory** platform helping freight forwarders classify Harmonized System (HS) tariff codes, check dangerous-goods regulations, and react to live port disruptions across thousands of tariff rulings, IMDG/IATA bulletins, and port advisories:

1. **The "Lost in the Middle" Degradation**: When 200 customs rulings and port advisories are concatenated into a single prompt, attention quality drops sharply for facts buried in the middle of the context. A critical IMDG lithium-battery segregation rule (`UN3480`) can be missed even though it was technically present in the prompt.
2. **Linear Cost & Latency Explosion**: Re-sending 100,000 tokens of static tariff schedules on every shipment inquiry inflates token spend by orders of magnitude and pushes time-to-first-token into tens of seconds.
3. **Stale Parametric Knowledge**: Tariff surcharges (such as Section 301 updates), EU Carbon Border Adjustment Mechanism (CBAM) thresholds, and weekly terminal congestion bulletins at Rotterdam (`NLRTM`) or Los Angeles (`USLAX`) change continuously—long after model weights were frozen.
4. **Brittle Single-Strategy Search**:
   - Pure **dense vector search** excels at conceptual intent (*"cold-chain biologics delayed at European port"*) but frequently blurs exact alphanumeric logistics codes (`UN3480` vs. `UN3481`, `HS 8507.60` vs. `HS 8507.20`, `NLRTM` vs. `DEHAM`).
   - Pure **keyword search (BM25)** nails exact identifiers (`UN3480`, `USLAX`) but misses vocabulary mismatches (*"red sea rerouting"* vs. *"Suez transit suspension via Cape of Good Hope"*).
   - **Vague user queries** (*"battery shipping delay to Holland"*) can cause even a good retriever to miss the exact regulatory ruling on the first attempt.

The **Retriever** pattern solves the scaling wall of context by inserting a dedicated, multi-stage information-selection pipeline in front of the reasoning element: **transform the query, execute high-recall search against an external corpus, and post-process candidates down to a compact, high-precision context bundle before generation**.

---

## 2. How the Retriever Pattern Works

Rather than treating search as a single opaque lookup, Chapter 7 models the **Retriever** as a **3-Stage Retrieval Pipeline** that systematically trades breadth for precision:

1. **Stage 1 — Query Processing**: Normalizes, embeds, or expands the raw user query into a search-ready representation (for example, generating a query vector with `task_type="RETRIEVAL_QUERY"` via an `EmbeddingProvider`).
2. **Stage 2 — High-Recall Search Execution**: Queries one or more external indexes (`VectorStore` for dense semantic similarity, `BM25SparseIndex` for sparse lexical matching, plus optional metadata/category filters) to cast a wide net (`fetch_k` candidates) so relevant records are not prematurely dropped.
3. **Stage 3 — High-Precision Post-Processing**: Refines the `fetch_k` candidates down to the final `top_k` results via score fusion (Reciprocal Rank Fusion) and/or cross-scoring reranking (`RelevanceReranker`), maximizing signal density per context token.

### Three Key Architectural Characteristics

| Characteristic | What It Means | Engineering Benefit |
| :--- | :--- | :--- |
| **1. Drastic Selectivity** | Compresses a corpus of thousands or millions of documents into a strict `top_k` budget (e.g., 3-5 records) before the downstream LLM ever sees them. | Eliminates context bloat, slashes prompt token cost, and keeps downstream reasoning sharply focused. |
| **2. Semantic Alignment** | Bridges conceptual vocabulary gaps between how operators phrase questions (*"Holland container terminal backlog"*) and how official bulletins are written (*"Port of Rotterdam NLRTM Europort berth congestion"*). | Surfaces relevant policy and disruption notices even when zero exact keywords overlap. |
| **3. Robust Query Sensitivity** | Combines exact-code lexical matching (`HybridRetriever`) with iterative relevance verification and query reformulation (`ResamplingRetriever`). | Handles both exact regulatory identifiers (`UN3480`, `HS 8507.60`) and underspecified operator questions without silent hallucination. |

### Agent Flow Diagram: Dense, Hybrid, and Resampling ("Active") Retrievers

```mermaid
flowchart LR
    subgraph DR["1. Retriever (3-Stage Dense Pipeline)"]
        direction LR
        DQ["RetrievalQuery"] --> DE["Stage 1: EmbeddingProvider (embed_query)"]
        DE --> DV["Stage 2: VectorStore (fetch_k Cosine Search)"]
        DV --> DRR["Stage 3: RelevanceReranker (fetch_k to top_k)"]
        DRR --> DOut["RetrievalResult (dense)"]
    end

    subgraph HR["2. HybridRetriever (Concurrent Dense + BM25 + RRF)"]
        direction LR
        HQ["RetrievalQuery"] --> HD["Dense Branch (VectorStore)"]
        HQ --> HS["Sparse Branch (BM25SparseIndex)"]
        HD --> HRRF["Reciprocal Rank Fusion (k=60)"]
        HS --> HRRF
        HRRF --> HRR["RelevanceReranker (top_k)"]
        HRR --> HOut["RetrievalResult (hybrid)"]
    end

    subgraph RR["3. ResamplingRetriever (Active Retrieval Loop)"]
        direction LR
        RQ["RetrievalQuery"] --> RBase["Base Retriever (Dense or Hybrid)"]
        RBase --> REval["RetrievalRelevanceEvaluator"]
        REval -- "is_relevant = True" --> ROut["RetrievalResult (resampling)"]
        REval -- "is_relevant = False (trial < n_max_trials)" --> RRef["QueryReformulatorElement"]
        RRef --> RBase
    end
```

---

## 3. Architectural Tradeoffs

### What You Gain

- **Grounded, Auditable Answers**: Downstream generation (`CustomsAdvisoryElement`) cites explicit `doc_id` references from the retrieved evidence, making every HS-code classification and disruption warning verifiable by customs brokers.
- **Dynamic Knowledge Without Retraining**: Adding a new port congestion advisory or tariff ruling requires only upserting a document into the index—zero fine-tuning and zero prompt re-engineering.
- **Controlled Token Economics**: Prompt size scales with `top_k` (constant), not with corpus size (`O(1)` prompt tokens regardless of whether the index holds 14 or 14 million documents).
- **Composable Precision Upgrades**: Because `Retriever`, `HybridRetriever`, and `ResamplingRetriever` all implement the exact same `Element[RetrievalQuery, RetrievalResult]` contract, teams can upgrade retrieval quality incrementally without rewriting downstream reasoning code.

### What It Costs (and How to Mitigate It)

- **Multi-Stage Latency Overhead**: Embedding + vector search + LLM reranking + optional active resampling adds sequential round trips compared to a single generation call.
  - *Mitigation*: Run dense and sparse branches concurrently via `asyncio.gather` in `HybridRetriever`, cap `n_max_trials` (default `3`) in `ResamplingRetriever`, and use compact Flash-tier models (`gemini-2.5-flash`) for reranking and relevance evaluation.
- **Recall Ceiling ("Garbage In, Garbage Out")**: No downstream prompt can recover a customs ruling that Stage 2 failed to retrieve.
  - *Mitigation*: Over-fetch in Stage 2 (`fetch_k = 8` for `top_k = 3`), pair dense embeddings with `BM25SparseIndex` via Reciprocal Rank Fusion so exact codes (`UN3480`, `HS 8507.60`) are never lost, and use `ResamplingRetriever` to reformulate underspecified queries.
- **Index Synchronization & Infrastructure Complexity**: Production vector databases require schema/dimension alignment, idempotent upserts, and health monitoring.
  - *Mitigation*: Decouple pattern logic behind a `VectorStore` protocol so unit tests and local development run zero-setup on `InMemoryVectorStore`, while production-realistic runs swap in `QdrantVectorStore` via a single flag (`--qdrant`).

---

## 4. Retriever Variants Compared

Chapter 7 progresses from a standard 3-stage dense retriever to hybrid fusion and active resampling. All three variants are implemented as first-class `Element[RetrievalQuery, RetrievalResult]` classes in `src/adp_patterns/patterns/retriever/`:

| Variant | Class in Repository | Search & Fusion Mechanism | Best Use Case |
| :--- | :--- | :--- | :--- |
| **3-Stage Dense Retriever** | `Retriever` | `EmbeddingProvider` -> `VectorStore` (`fetch_k`) -> optional `RelevanceReranker` (`top_k`). | Conceptual queries where semantic intent matters more than exact alphanumeric tokens. |
| **Hybrid Retriever** | `HybridRetriever` | Concurrent `asyncio.gather` of Dense (`VectorStore`) + Sparse (`BM25SparseIndex`) -> **Reciprocal Rank Fusion (RRF)** -> optional `RelevanceReranker`. | Domain corpora mixing conceptual language with exact codes (`UN3480`, `HS 8507.60`, `NLRTM`, `USLAX`). |
| **Resampling ("Active") Retriever** | `ResamplingRetriever` | Composes Chapter 5's resampling mindset: Retrieve -> `RetrievalRelevanceEvaluator` -> if insufficient, `QueryReformulatorElement` rewrites query and retries up to `n_max_trials`. | Ambiguous, colloquial, or underspecified user queries where single-shot retrieval misses critical evidence. |

### Why Reciprocal Rank Fusion (RRF)?

Dense cosine similarity scores (`[0.0, 1.0]`) and Okapi BM25 scores (`[0.0, +inf)`) live on incompatible numerical scales. Summing raw scores lets whichever scale has larger variance dominate. **Reciprocal Rank Fusion** (`fusion.py`) ignores raw score magnitudes and fuses purely by rank position across every retrieval list $R$:

$$\text{RRF}(d) = \sum_{r \in R} \frac{1}{k + \text{rank}_r(d)}$$

With the standard smoothing constant $k = 60$:
- A document ranked `#1` in both Dense and BM25 receives $\frac{1}{61} + \frac{1}{61} = 0.03279$, decisively outranking a document ranked `#1` in only one list ($\frac{1}{61} = 0.01639$).
- No fragile score-normalization hyperparameters are required, and ties break deterministically by `doc_id`.

---

## 5. Real-World Scenario: Global Logistics Customs HS-Code Classification & Freight Disruption Advisory

To showcase all three Retriever variants and pluggable vector backends together, we build **`SupplyChainAdvisoryEngine`**, an asynchronous trade-compliance and logistics disruption advisor backed by a curated 14-document corpus (`corpus.py`) spanning customs tariff rulings, IMDG/IATA hazmat regulations, live port congestion bulletins, trade compliance rules, and Incoterms policies.

### End-to-End Architecture (`SupplyChainAdvisoryEngine`)

```mermaid
flowchart TD
    Corpus["Curated Logistics Corpus (14 Docs: HS Tariffs, Hazmat, Port Bulletins)"] --> EmbedIdx["EmbeddingProvider (HashSemanticEmbedder or GeminiEmbedder)"]
    Corpus --> BM25["BM25SparseIndex (Pure Python Okapi BM25)"]
    EmbedIdx --> Store{"VectorStore Protocol"}
    Store -- "Default (Zero-Setup)" --> MemStore["InMemoryVectorStore (Cosine Similarity)"]
    Store -- "Optional (--qdrant)" --> QdrantStore["QdrantVectorStore (REST -> Docker Qdrant :6333)"]

    Req["ShipmentAdvisoryRequest"] --> V1["Retriever (3-Stage Dense)"]
    Req --> V2["HybridRetriever (Dense + BM25 + RRF)"]
    Req --> V3["ResamplingRetriever (Active Retrieve-Eval-Reformulate)"]

    MemStore --> V1
    QdrantStore --> V1
    MemStore --> V2
    QdrantStore --> V2
    BM25 --> V2
    V2 --> V3

    V3 --> Eval["RetrievalRelevanceEvaluator"]
    Eval -- "Fail" --> Reform["QueryReformulatorElement"]
    Reform --> V3

    V1 --> Report["SupplyChainAdvisoryReport"]
    V2 --> Report
    V3 --> Advisor["CustomsAdvisoryElement (Grounded Synthesis)"]
    Advisor --> Report
```

### Module-by-Module Deep Dive

Every class resides in its own dedicated `snake_case` module under `src/adp_patterns/patterns/retriever/`:

- **Embedding & Vector Storage Ports and Adapters**:
  - `embedding_provider.py` (`EmbeddingProvider`): Structural `Protocol` defining `dimensions`, `embed_documents(texts)`, and `embed_query(text)`.
  - `hash_semantic_embedder.py` (`HashSemanticEmbedder`): Deterministic, zero-dependency offline embedder projecting token, n-gram, and logistics-synonym features into normalized vectors so offline demos and `pytest` run immediately without API keys.
  - `gemini_embedder.py` (`GeminiEmbedder`): Live `google-genai` async adapter invoking `await client.aio.models.embed_content(model="gemini-embedding-001", contents=..., config=types.EmbedContentConfig(task_type=..., output_dimensionality=768))` with `RETRIEVAL_DOCUMENT` for indexing and `RETRIEVAL_QUERY` for queries.
  - `vector_store.py` (`VectorStore`): Structural `Protocol` defining `backend_name`, `upsert(documents, embeddings)`, and `search(query_embedding, top_k, category_filter, metadata_filters)`.
  - `in_memory_vector_store.py` (`InMemoryVectorStore`): Zero-setup pure-Python cosine similarity store with metadata and category filtering.
  - `qdrant_vector_store.py` (`QdrantVectorStore`): Containerized Qdrant REST adapter using pure Python stdlib (`urllib.request` via `asyncio.to_thread`, zero extra dependencies) targeting Qdrant on `http://localhost:6333`.
- **Sparse Search, Fusion & Post-Processing**:
  - `bm25_sparse_index.py` (`BM25SparseIndex`): Pure-Python Okapi BM25 (`k1=1.5`, `b=0.75`) preserving exact alphanumeric logistics identifiers (`UN3480`, `8507.60`, `NLRTM`, `USLAX`).
  - `fusion.py`: Pure functions `reciprocal_rank_fusion` (`k=60`) and `cosine_similarity`.
  - `relevance_reranker.py` (`RelevanceReranker`): LLM-backed cross-scoring reranker narrowing `fetch_k` candidates down to the highest-precision `top_k` results.
- **Core Retriever Elements**:
  - `retriever.py` (`Retriever`): Canonical 3-stage dense retrieval pipeline.
  - `hybrid_retriever.py` (`HybridRetriever`): Concurrent dense + BM25 search via `asyncio.gather`, fused with RRF and refined via optional reranking.
  - `retrieval_relevance_evaluator.py` (`RetrievalRelevanceEvaluator`): `IntelligentElement` verifying whether retrieved documents contain sufficient evidence to answer the query.
  - `query_reformulator_element.py` (`QueryReformulatorElement`): `IntelligentElement` generating targeted alternative queries when relevance evaluation fails.
  - `resampling_retriever.py` (`ResamplingRetriever`): Active retrieve-evaluate-reformulate loop bounded by `n_max_trials`.
- **Domain Orchestration, Corpus & Data Models**:
  - `customs_advisory_element.py` (`CustomsAdvisoryElement`): Grounded synthesis element emitting `CustomsAdvisory` with explicit `cited_doc_ids`.
  - `supply_chain_advisory_engine.py` (`SupplyChainAdvisoryEngine`): End-to-end orchestrator running all three Retriever variants and grounding the final customs advisory.
  - `corpus.py` (`build_logistics_corpus`) & `mock_rules.py` (`build_retriever_mock_rules`): 14 curated logistics documents and deterministic offline mock rules.
  - `models/`: `DocumentCategory`, `KnowledgeDocument`, `RetrievalQuery`, `RetrievedDocument`, `RetrievalResult`, `RerankJudgment`, `RerankBatchOutput`, `RelevanceAssessment`, `QueryReformulation`, `ShipmentAdvisoryRequest`, `CustomsAdvisory`, and `SupplyChainAdvisoryReport`.

### Three Scenarios Demonstrated

1. **Scenario 1 — Exact Hazmat & HS-Code Lookup (`SHP-2026-4410`: Standalone Lithium-Ion Battery Modules, `UN3480` / `HS 8507.60`)**:
   - Highlights why `HybridRetriever` outperforms dense-only search when exact regulatory codes (`UN3480` vs. `UN3481`, `HS 8507.60` vs. `HS 8507.20`) dictate legal compliance and packing instructions (`IATA PI 965`).
2. **Scenario 2 — Multi-Signal Port Disruption & Rerouting (`SHP-2026-4418`: Shanghai to Rotterdam `NLRTM` Medical Cold-Chain Freight)**:
   - Combines semantic intent (*"European terminal congestion and Suez rerouting"*) with exact port codes (`NLRTM`, `EGPSD`) and cold-chain tariff compliance (`HS 3004.90`).
3. **Scenario 3 — Underspecified Operator Query Triggering Active Resampling (`SHP-2026-4425`: *"battery shipping delay to Holland"*)**:
   - Trial 1 retrieves broad, low-specificity matches; `RetrievalRelevanceEvaluator` flags missing HS-code and port-code evidence; `QueryReformulatorElement` rewrites the query to include `"HS 8507.60 UN3480 lithium-ion Rotterdam NLRTM terminal congestion"`, and Trial 2 passes relevance evaluation cleanly.

---

## 6. Optional Docker Setup (Qdrant Vector Database)

The repository runs out-of-the-box with **zero Docker containers** using `InMemoryVectorStore`. When you want to run the exact same `SupplyChainAdvisoryEngine` against a real containerized vector database, start the pinned Qdrant service defined in `docker-compose.yml` at the repository root:

```bash
# Start Qdrant v1.13.4 in the background (exposes REST API on localhost:6333)
docker compose up -d qdrant

# Verify the Qdrant healthcheck is healthy
docker compose ps
```

When finished, stop and optionally remove the container volume:

```bash
docker compose down
```

---

## 7. How to Run

The repository runs out-of-the-box with **zero API key and zero Docker containers required** via deterministic Mock/Demo mode (`MockLLMClient` + `HashSemanticEmbedder` + `InMemoryVectorStore`), and switches seamlessly to live Google Gemini (`gemini-2.5-flash` + `gemini-embedding-001`) and/or Docker Qdrant (`--qdrant`).

### Prerequisites & Installation

```bash
# Create a virtual environment (Python 3.12+)
python3 -m venv .venv
source .venv/bin/activate

# Install the package with dev dependencies
pip install -e ".[dev]"
```

### Option A: Zero-Cost Offline Demo Mode (In-Memory Default)

```bash
# Auto-detects missing GEMINI_API_KEY and runs MockLLMClient + HashSemanticEmbedder + InMemoryVectorStore
python examples/run_retriever_logistics.py

# Or explicitly force mock mode even if GEMINI_API_KEY is set
python examples/run_retriever_logistics.py --mock
```

### Option B: Live Google Gemini Mode (In-Memory Vector Store)

```bash
export GEMINI_API_KEY="your-gemini-api-key"
python examples/run_retriever_logistics.py
```

### Option C: Containerized Qdrant Vector Store (Works With Mock or Live Gemini)

```bash
# 1. Start local Qdrant container
docker compose up -d qdrant

# 2. Run against Qdrant (add --mock for offline LLM/embeddings, or set GEMINI_API_KEY for live)
python examples/run_retriever_logistics.py --qdrant --mock

# Optional custom Qdrant URL
python examples/run_retriever_logistics.py --qdrant --qdrant-url http://localhost:6333 --mock
```

### Running the Test Suite

```bash
pytest tests/patterns/retriever/
```

All tests execute deterministically without external services or API keys and verify:
- 3-stage dense retrieval (`Retriever`) with `HashSemanticEmbedder`, `InMemoryVectorStore`, category/metadata filtering, and `RelevanceReranker`
- Pure-Python Okapi BM25 exact-code retrieval (`BM25SparseIndex`), concurrent dense + sparse execution (`HybridRetriever`), and mathematically exact Reciprocal Rank Fusion (`reciprocal_rank_fusion`)
- Active retrieve-evaluate-reformulate loops, retry convergence, and `n_max_trials` exhaustion behavior in `ResamplingRetriever`
- `QdrantVectorStore` REST request/response contract (collection creation, deterministic UUIDv5 upserts, filtered queries) via mocked HTTP transport
- End-to-end `SupplyChainAdvisoryEngine` grounding with cited `doc_id`s
