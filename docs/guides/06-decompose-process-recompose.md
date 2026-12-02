# Pattern 06: The Decompose-Process-Recompose (DPR) Pattern — Handling Large Inputs with Accuracy

*Based on Chapter 8 of Agent Design Patterns (Peter Belcak, Manning MEAP v2) — demonstrated with an original Cloud SRE / Observability scenario.*

---

## 1. The Problem: Why Long Context Windows Still Fail Under Load

Modern frontier models advertise context windows of 128K to 1M+ tokens, tempting teams to dump an entire production incident telemetry export into a single prompt and ask for a root-cause postmortem. In real **Cloud SRE and Observability** operations, that monolithic approach fails predictably along three failure modes:

Consider a **Sev-1 Distributed Microservices Outage** (`INC-2026-0418`) hitting an e-commerce checkout platform (`api-gateway`, `checkout-svc`, `payment-svc`, `inventory-svc`, `pgbouncer-pool`, and `pg-orders-primary`). Over a 45-minute incident window, observability pipelines emit thousands of structured log lines, Prometheus metric anomaly snapshots, Kubernetes scheduling and OOM events, and OpenTelemetry trace spans:

1. **The "Lost in the Middle" Effect**: Transformer attention is sharply U-shaped—models recall tokens at the very beginning and very end of a prompt far better than facts buried in the middle. A single OpenTelemetry span at minute `14:11Z` showing canary release `checkout-svc v4.18.2 (commit=9f3c2a1)` leaking uncommitted PostgreSQL transactions can be completely overlooked when sandwiched between 30 minutes of noisy downstream HTTP 503 logs.
2. **Attention Saturation & Signal Dilution**: As unrelated modalities (K8s HPA scaling chatter, gRPC retry storms, Prometheus alert bursts) compete for the same attention budget, the model conflates secondary symptoms (`payment-svc` `DEADLINE_EXCEEDED` and pod restarts) with the primary root cause (`pgbouncer` transaction pool exhaustion).
3. **Needle-in-a-Haystack Degradation**: When an on-call engineer asks a pinpoint forensic question—*"Which exact deployment revision or commit triggered the PgBouncer connection pool leak?"*—passing the raw 45-minute dump forces the LLM to perform full-attention scanning over 99% irrelevant noise, inflating latency and error rates.

The **Decompose-Process-Recompose (DPR)** pattern solves this structurally instead of hoping for larger context windows: **partition the massive input into bounded, high-signal fragments; process each fragment independently and concurrently at full attention resolution; and recompose the partial findings into a single cohesive answer that conceals the underlying fragmentation**.

---

## 2. How the DPR Pattern Works

DPR mirrors the classic Map-Reduce paradigm adapted for probabilistic reasoning elements:

1. **Stage 1 — Decompose (`decomposer: Element[InputT, list[FragmentT]]`)**: Deterministically or semantically splits a large composite input (`IncidentTelemetryBundle`) into `N` bounded fragments (`list[TelemetryFragment]`), optionally preserving boundary overlap so causal transitions across slice edges are never severed.
2. **Stage 2 — Process (`processor: Element[FragmentT, IntermediateT]`)**: Runs an independent, high-resolution reasoning element across every fragment concurrently via `asyncio.gather` (optionally bounded by an `asyncio.Semaphore` for API rate-limit control). Each invocation sees only one focused slice, eliminating attention saturation.
3. **Stage 3 — Recompose (`recomposer: Element[list[IntermediateT], OutputT]`)**: Synthesizes all `N` structured intermediate findings (`list[FragmentFinding]`) into one unified, deduplicated output (`PostmortemSynthesis`) that hides every trace of chunking from the final consumer.

### Four Decomposition Strategies

Choosing the right decomposition axis is the most consequential architectural decision in DPR:

| Strategy | How It Partitions Input | SRE / Production Example | Boundary Risk & Mitigation |
| :--- | :--- | :--- | :--- |
| **1. Spatial** | Splits by physical, geometric, or topological region (tiles, racks, availability zones, service clusters). | Partitioning a multi-region mesh outage by availability zone (`us-east-1a`, `us-east-1b`, `eu-west-1a`). | Cross-zone failover cascades; mitigate by tagging shared upstream dependencies. |
| **2. Temporal** | Slices time-ordered streams into fixed or adaptive time windows. | Splitting a 45-minute Sev-1 outage (`14:00Z-14:45Z`) into 15-minute windows (`W0`, `W1`, `W2`). | Causal events straddling a window edge (deploy at `14:09:50Z`, spike at `14:10:05Z`); mitigate with **sliding overlap windows** (e.g., 3-minute overlap). |
| **3. Semantic** | Groups content by logical topic, section heading, or domain concept. | Grouping incident artifacts by lifecycle phase (Detection, Triage, Mitigation, Recovery) or microservice domain. | Misclassified hybrid records; mitigate with multi-label metadata tags. |
| **4. Technical / Modality** | Separates heterogeneous data formats or telemetry signals into uniform streams. | Splitting raw incident dumps by modality: Service Logs, Metric Snapshots, Kubernetes Events, and Distributed Traces. | Cross-modality correlation deferred to Recompose; mitigate by anchoring every fragment with UTC timestamps and service names. |

In this repository, `TelemetryDecomposer` implements a **hybrid Temporal + Technical/Modality strategy with configurable overlap**: it partitions events first by `TelemetryModality` and then by overlapping UTC time windows, guaranteeing both format homogeneity and causal continuity across window boundaries.

### Four Key Architectural Characteristics

| Characteristic | What It Means | Engineering Benefit |
| :--- | :--- | :--- |
| **1. Isomorphic Decomposition** | Every fragment emitted by the decomposer conforms to the exact same typed contract (`TelemetryFragment`). | A single `processor` element (`FragmentAnalyzerElement` or `RootCauseVoterElement`) handles all `N` fragments uniformly without modality-specific branching in the DPR orchestrator. |
| **2. Processing Injectivity** | Distinct fragments produce distinct, traceable intermediate outputs (`FragmentFinding` tagged with `fragment_id`, `modality`, and `window_label`) without collapsing evidence prematurely. | Every anomaly, metric spike, and trace span remains auditable back to its originating slice before synthesis. |
| **3. Many-to-One Compositionality** | The recomposer accepts an arbitrary-length sequence `list[IntermediateT]` and folds it into a single strongly typed `OutputT` (`PostmortemSynthesis` or `RemediationPlan`). | Scales cleanly from 2 fragments to 50+ fragments without changing downstream consumer contracts. |
| **4. Fragmentation Concealment** | The recomposer reconciles overlapping observations, aligns timestamps chronologically, and writes a seamless narrative with zero references to *"Chunk 2"* or *"Fragment 4"*. | End users and SRE stakeholders receive a publication-grade postmortem that reads as though a single omniscient engineer analyzed the entire outage at once. |

### Agent Flow Diagram: Core DPR and Its Three Compositional Variants

```mermaid
flowchart LR
    subgraph CoreDPR["1. Core DPR (Decompose-Process-Recompose)"]
        direction LR
        I1["IncidentTelemetryBundle"] --> D1["TelemetryDecomposer (Modality + Temporal Overlap)"]
        D1 --> P1["FragmentAnalyzerElement (N Concurrent Calls)"]
        P1 --> R1["PostmortemRecomposerElement (Fragmentation Concealment)"]
        R1 --> O1["PostmortemSynthesis"]
    end

    subgraph DevVoter["2. DecomposeVoter (DPR + Ch 6 Voter)"]
        direction LR
        I2["IncidentTelemetryBundle"] --> D2["TelemetryDecomposer"]
        D2 --> P2["RootCauseVoterElement (1 Vote Per Fragment)"]
        P2 --> V2["reconcile_majority_votes (Tally + Shannon Entropy)"]
        V2 --> O2["MajorityVoteResult (RootCauseVote)"]
    end

    subgraph DevRet["3. DecomposeRetriever (DPR + Ch 7 Ephemeral Hybrid Index)"]
        direction LR
        I3["DecomposeRetrievalRequest (Bundle + Forensic Query)"] --> D3["TelemetryDecomposer"]
        D3 --> IDX["Ephemeral InMemoryVectorStore + BM25SparseIndex"]
        IDX --> HR3["HybridRetriever (Dense + BM25 + RRF)"]
        HR3 --> O3["RetrievalResult (Forensic Needle)"]
    end

    subgraph RetPR["4. RetrieverProcessRecompose (Ch 7 Retriever + DPR Process-Recompose)"]
        direction LR
        I4["RetrievalQuery (Runbook Search)"] --> HR4["Pre-Indexed HybridRetriever (SRE Runbooks)"]
        HR4 --> P4["RunbookAnalyzerElement (N Concurrent Extracts)"]
        P4 --> R4["RemediationRecomposerElement"]
        R4 --> O4["RemediationPlan"]
    end
```

---

## 3. Architectural Tradeoffs

### What You Gain

- **High-Resolution Accuracy on Massive Inputs**: Each `processor` call operates on a compact, focused slice, eliminating "lost in the middle" blind spots and attention saturation.
- **Wall-Clock Latency Parallelization**: Because fragments are processed concurrently via `asyncio.gather`, end-to-end latency stays close to $T_{\text{decompose}} + \max_{i}(T_{\text{process}, i}) + T_{\text{recompose}}$ rather than scaling linearly with fragment count $N$.
- **Natural Composition with Earlier Patterns**: DPR's clean three-stage boundary makes it trivial to swap Stage 3 for Chapter 6's deterministic `reconcile_majority_votes` (`DecomposeVoter`), replace Stages 2-3 with Chapter 7's ephemeral `HybridRetriever` (`DecomposeRetriever`), or replace Stage 1 with a pre-indexed `Retriever` (`RetrieverProcessRecompose`).
- **Deterministic Concurrency Bounding**: Passing `max_concurrency` wraps fragment execution in an `asyncio.Semaphore`, preventing provider rate-limit (`429`) bursts when fragment counts spike during major outages.

### What It Costs (and How to Mitigate It)

- **Linear Token & Call Scaling (`O(N + 1)`)**: Processing $N$ fragments repeats the system instruction and output schema $N$ times, plus one final recomposition call.
  - *Mitigation*: Size fragments to maximize signal per call (avoid micro-fragmenting into single log lines), use fast Flash-tier models (`gemini-2.5-flash`) for Stage 2 extraction, and use `DecomposeRetriever` when you only need a specific needle rather than exhaustive synthesis.
- **Boundary Context Loss**: Splitting a stream can separate a cause (canary rollout at `14:09:50Z`) from its immediate effect (connection pool exhaustion at `14:10:05Z`).
  - *Mitigation*: Configure temporal overlap (`overlap_minutes=3`) in `TelemetryDecomposer` and instruct `PostmortemRecomposerElement` to deduplicate events that appear in overlapping prefixes.
- **Recomposer Bottleneck at Extreme Scale**: If $N$ is very large (hundreds of fragments), the list of `IntermediateT` summaries can itself grow large.
  - *Mitigation*: Keep `FragmentFinding` schemas compact and structured, or apply hierarchical (tree-style) recomposition by nesting `DPR` stages.

---

## 4. DPR vs. Voter vs. Retriever

Because DPR, Voter (Chapter 6), and Retriever (Chapter 7) all fan out work or manage information volume, choosing the right pattern depends on the shape of your input and accuracy goal:

| Dimension | **Voter** (Chapter 6) | **Retriever** (Chapter 7) | **DPR** (Chapter 8) |
| :--- | :--- | :--- | :--- |
| **Core Problem Solved** | Single-call stochastic variance & model disagreement on a **small/bounded** input. | Corpus too large to fit in context; only a **small subset** (`top_k`) is relevant to the query. | Single input too large or dense for accurate full-context attention, yet **all or most** of it must be examined. |
| **What Runs in Parallel** | $N$ trials or specialist judges on the **exact same input**. | Dense + BM25 search branches against an **external pre-indexed corpus**. | 1 processor call per **distinct fragment** of a decomposed input (`N` slices). |
| **Output Aggregation** | Deterministic reconciliation (majority vote, Shannon entropy, mean/median) or non-reductive union. | Rank fusion (RRF) and cross-scoring reranking down to `top_k` documents. | Many-to-one LLM synthesis (`recomposer`) with **fragmentation concealment**. |
| **When to Compose Them** | Use **`DecomposeVoter`** when you need consensus classification across slices of a massive input. | Use **`DecomposeRetriever`** for one-off needle search without a persistent vector DB; use **`RetrieverProcessRecompose`** when retrieved documents each need deep per-document analysis. | Core **`DPR`** for exhaustive synthesis (postmortems, audits, multi-source incident timelines). |

---

## 5. DPR Variants Compared

All four Chapter 8 architectures are implemented as first-class, strongly typed `Element` subclasses in `src/adp_patterns/patterns/dpr/`:

| Variant | Class in Repository | Composition | Cloud SRE Use Case |
| :--- | :--- | :--- | :--- |
| **1. Core DPR** | `DPR[InputT, FragmentT, IntermediateT, OutputT]` | `decomposer` -> concurrent `processor` -> `recomposer` | Synthesizes all overlapping telemetry slices (logs, metrics, K8s events, traces) into one unified `PostmortemSynthesis` with fragmentation concealment. |
| **2. Decompose-Voter** | `DecomposeVoter[InputT, FragmentT, VoteT, ResultT]` | `decomposer` -> concurrent `voter_element` -> Chapter 6 `reconcile_majority_votes` | Each telemetry fragment casts a `RootCauseVote`; deterministic tally + **Shannon entropy** establishes consensus root-cause domain and flags high-entropy multi-factor ambiguity for escalation. |
| **3. Decompose-Retriever** | `DecomposeRetriever[InputT, FragmentT]` | `decomposer` -> ephemeral `InMemoryVectorStore` + `BM25SparseIndex` + Chapter 7 `HybridRetriever` | Answers needle-in-a-haystack forensic queries (*"Which commit leaked PgBouncer transactions?"*) over a raw incident dump on demand—zero pre-indexed vector database required. |
| **4. Retriever-Process-Recompose** | `RetrieverProcessRecompose[IntermediateT, OutputT]` | Pre-indexed Chapter 7 `HybridRetriever` -> concurrent `processor` -> `recomposer` | Retrieves relevant historical SRE runbooks/postmortems, extracts actionable mitigations from each runbook independently at high resolution, and recomposes a unified `RemediationPlan`. |

---

## 6. Real-World Scenario: Cloud SRE Distributed Microservices Outage Postmortem & Telemetry Synthesizer

To demonstrate all four DPR configurations working together in a single production-grade workflow, we build **`OutagePostmortemEngine`**, an asynchronous SRE incident intelligence pipeline operating on **Incident `INC-2026-0418`**:

- **The Incident**: A 45-minute Sev-1 checkout outage (`14:00Z` to `14:45Z`) affecting `api-gateway`, `checkout-svc`, `payment-svc`, `inventory-svc`, `pgbouncer-pool`, and `pg-orders-primary`.
- **The Hidden Needle**: At `14:09:50Z`, canary release `checkout-svc v4.18.2 (commit=9f3c2a1)` introduced an unclosed `async with` retry path that leaked `idle in transaction` PostgreSQL connections, exhausting `pgbouncer` (`max_client_conn=500`) by `14:12Z`, cascading into `payment-svc` gRPC `DEADLINE_EXCEEDED` storms, `CrashLoopBackOff` pod restarts, and a `38%` HTTP 503 spike at `api-gateway` until canary rollback at `14:34Z`.
- **The Multi-Source Input (`OutageAnalysisRequest`)**:
  1. `IncidentTelemetryBundle`: 24+ timestamped events spanning `SERVICE_LOGS`, `METRIC_SNAPSHOTS`, `KUBERNETES_EVENTS`, and `DISTRIBUTED_TRACES`.
  2. `forensic_query`: Pinpoint needle query targeting the exact commit and connection-pool exhaustion mechanism.
  3. `remediation_query`: Query against a curated 8-document historical SRE runbook and postmortem precedent corpus (`runbook_corpus.py`).

### End-to-End Architecture (`OutagePostmortemEngine`)

```mermaid
flowchart TD
    Req["OutageAnalysisRequest (TelemetryBundle + Forensic Query + Remediation Query)"] --> Engine["OutagePostmortemEngine (Concurrent asyncio.gather Across 4 Pipelines)"]

    Engine --> P1["Pipeline 1: Core DPR"]
    Engine --> P2["Pipeline 2: DecomposeVoter"]
    Engine --> P3["Pipeline 3: DecomposeRetriever"]
    Engine --> P4["Pipeline 4: RetrieverProcessRecompose"]

    subgraph S1["Exhaustive Telemetry Postmortem"]
        P1 --> Dec1["TelemetryDecomposer (Modality + Overlapping Windows)"]
        Dec1 --> FragA["FragmentAnalyzerElement (N Concurrent Calls)"]
        FragA --> PostR["PostmortemRecomposerElement"]
        PostR --> Out1["PostmortemSynthesis"]
    end

    subgraph S2["Consensus Root-Cause Classification"]
        P2 --> Dec2["TelemetryDecomposer"]
        Dec2 --> VoteE["RootCauseVoterElement (Per-Fragment Vote)"]
        VoteE --> Tally["reconcile_majority_votes (Ch 6 + Shannon Entropy)"]
        Tally --> Out2["MajorityVoteResult (RootCauseVote)"]
    end

    subgraph S3["On-Demand Forensic Needle Search"]
        P3 --> Dec3["TelemetryDecomposer"]
        Dec3 --> Eph["Ephemeral InMemoryVectorStore + BM25SparseIndex"]
        Eph --> Hyb3["HybridRetriever (Ch 7 RRF)"]
        Hyb3 --> Out3["RetrievalResult (Forensic Needle)"]
    end

    subgraph S4["Runbook-Grounded Remediation"]
        Runbooks["Curated SRE Runbook Corpus (8 Docs)"] --> Hyb4["Pre-Indexed HybridRetriever (Ch 7)"]
        P4 --> Hyb4
        Hyb4 --> RunA["RunbookAnalyzerElement (Per-Runbook Extract)"]
        RunA --> RemR["RemediationRecomposerElement"]
        RemR --> Out4["RemediationPlan"]
    end

    Out1 --> Report["OutagePostmortemReport"]
    Out2 --> Report
    Out3 --> Report
    Out4 --> Report
```

### Module-by-Module Deep Dive

Every class resides in its own dedicated `snake_case` module under `src/adp_patterns/patterns/dpr/`:

- **Core DPR & Compositional Pattern Primitives**:
  - `dpr.py` (`DPR[InputT, FragmentT, IntermediateT, OutputT]`): Canonical Decompose -> concurrent Process (`asyncio.gather` + optional `max_concurrency` semaphore) -> Recompose pipeline.
  - `decompose_voter.py` (`DecomposeVoter[InputT, FragmentT, VoteT, ResultT]`): Composes DPR decomposition with Chapter 6's `reconcile_majority_votes` and Shannon entropy escalation detection.
  - `decompose_retriever.py` (`DecomposeRetriever[InputT, FragmentT]`): Composes DPR decomposition with ephemeral per-request `InMemoryVectorStore` + `BM25SparseIndex` + Chapter 7's `HybridRetriever` for zero-infrastructure needle-in-a-haystack search.
  - `retriever_process_recompose.py` (`RetrieverProcessRecompose[IntermediateT, OutputT]`): Composes a pre-indexed Chapter 7 `Retriever` / `HybridRetriever` with DPR's concurrent Process and Recompose stages.
- **SRE Domain Decomposer, Processors & Recomposers**:
  - `telemetry_decomposer.py` (`TelemetryDecomposer`): Hybrid Technical/Modality + Temporal windowing decomposer with configurable `window_minutes` and `overlap_minutes`.
  - `fragment_analyzer_element.py` (`FragmentAnalyzerElement`): `IntelligentElement` extracting per-fragment anomalies, timeline highlights, and suspected services (`task_tag="dpr_fragment_analysis"`).
  - `postmortem_recomposer_element.py` (`PostmortemRecomposerElement`): `IntelligentElement` synthesizing all `FragmentFinding` objects into a seamless `PostmortemSynthesis` with strict fragmentation concealment (`task_tag="dpr_postmortem_recompose"`).
  - `root_cause_voter_element.py` (`RootCauseVoterElement`): `IntelligentElement` casting a structured `RootCauseVote` per telemetry fragment (`task_tag="dpr_root_cause_vote"`).
  - `runbook_analyzer_element.py` (`RunbookAnalyzerElement`): `IntelligentElement` extracting symptoms, immediate mitigations, preventive actions, and rollback triggers from each retrieved SRE runbook (`task_tag="dpr_runbook_analysis"`).
  - `remediation_recomposer_element.py` (`RemediationRecomposerElement`): `IntelligentElement` merging per-runbook extracts into a single deduplicated `RemediationPlan` (`task_tag="dpr_remediation_recompose"`).
- **End-to-End Orchestrator, Fixtures & Data Models**:
  - `outage_postmortem_engine.py` (`OutagePostmortemEngine`): Runs all four DPR pipelines concurrently via `asyncio.gather` and emits `OutagePostmortemReport`.
  - `telemetry_fixture.py` (`build_sample_outage_request`), `runbook_corpus.py` (`build_sre_runbook_corpus`), and `mock_rules.py` (`build_dpr_mock_rules`): Realistic Sev-1 `INC-2026-0418` telemetry bundle, 8 curated SRE runbooks, and deterministic offline mock rules.
  - `models/`: `TelemetryModality`, `RootCauseDomain`, `TelemetryEvent`, `IncidentTelemetryBundle`, `TelemetryFragment`, `FragmentFinding`, `PostmortemSynthesis`, `RootCauseVote`, `DecomposeRetrievalRequest`, `RunbookActionExtract`, `RemediationPlan`, `OutageAnalysisRequest`, and `OutagePostmortemReport`.

---

## 7. How to Run

The repository runs out-of-the-box with **zero API key and zero external infrastructure required** via deterministic Mock/Demo mode (`MockLLMClient` + `HashSemanticEmbedder` + `InMemoryVectorStore`), and switches seamlessly to live Google Gemini (`gemini-2.5-flash` + `gemini-embedding-001`) when `GEMINI_API_KEY` is configured.

### Prerequisites & Installation

```bash
# Create a virtual environment (Python 3.12+)
python3 -m venv .venv
source .venv/bin/activate

# Install the package with dev dependencies
pip install -e ".[dev]"
```

### Option A: Zero-Cost Offline Demo Mode

```bash
# Auto-detects missing GEMINI_API_KEY and runs deterministically offline
python examples/run_dpr_sre_postmortem.py

# Or explicitly force mock mode even if GEMINI_API_KEY is set
python examples/run_dpr_sre_postmortem.py --mock
```

### Option B: Live Google Gemini Mode

```bash
export GEMINI_API_KEY="your-gemini-api-key"
python examples/run_dpr_sre_postmortem.py
```

### Running the Test Suite

```bash
pytest tests/patterns/dpr/
```

All tests execute deterministically without external services or API keys and verify:
- Hybrid modality + temporal overlap decomposition (`TelemetryDecomposer`), preserving boundary events across adjacent windows
- Core `DPR` concurrent fragment fan-out (`asyncio.gather`), `max_concurrency` semaphore bounding, empty-fragment validation, and fragmentation-concealed recomposition
- `DecomposeVoter` consensus root-cause tallying, Shannon entropy computation, and high-entropy escalation flags via Chapter 6's `reconcile_majority_votes`
- `DecomposeRetriever` ephemeral per-request `InMemoryVectorStore` + `BM25SparseIndex` + `HybridRetriever` needle-in-a-haystack forensic retrieval with zero cross-request index bleed
- `RetrieverProcessRecompose` pre-indexed runbook retrieval, concurrent per-runbook extraction, and unified `RemediationPlan` recomposition
- End-to-end `OutagePostmortemEngine` orchestration producing a validated `OutagePostmortemReport`
