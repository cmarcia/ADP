# Agent Design Patterns (ADP) in Python

A clean, production-grade Python reference repository implementing the elementary **Agent Design Patterns** catalog (aligned with *Agent Design Patterns*, Peter Belcak, Manning MEAP v2). Every pattern is illustrated with an original real-world industry scenario, strict Pydantic v2 contracts, native `asyncio` concurrency, and a deterministic offline mock mode so you can run every example and test suite with zero API cost.

---

## Key Engineering Principles

- **Zero-Cost Out-of-the-Box Execution**: Every pipeline runs immediately without an API key via `MockLLMClient`, exercising the exact same async control flow and Pydantic v2 schema validation as live calls.
- **Hexagonal LLM Boundary**: All patterns depend solely on the `LLMClient` protocol. Live execution uses the current `google-genai` SDK (`client.aio`) targeting `gemini-2.5-flash`.
- **Strict Modularity**: One Python class per `snake_case` file, dedicated `models/` subpackages with explicit `__all__`, top-level imports only, and zero import-time side effects.
- **Modern Python 3.12+**: PEP 695 generic classes, `StrEnum`, frozen Pydantic v2 models, and full `pytest-asyncio` test coverage.

---

## Quick Start

### 1. Install Dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Run in Mock / Demo Mode (No API Key Required)

When `GEMINI_API_KEY` is unset, or when `--mock` is passed, the CLI automatically runs against deterministic `MockLLMClient` rules:

```bash
python examples/run_errand_pr_triage.py --mock
python examples/run_guardrail_marketplace.py --mock
python examples/run_resampler_meal_planner.py --mock
python examples/run_voter_soc_triage.py --mock
python examples/run_retriever_logistics.py --mock
python examples/run_dpr_sre_postmortem.py --mock
python examples/run_router_deal_desk.py --mock
```

Optional: run Pattern 05 (`Retriever`) against a containerized Qdrant vector database (pinned `qdrant/qdrant:v1.13.4`):

```bash
docker compose up -d qdrant
python examples/run_retriever_logistics.py --qdrant --mock
```

### 3. Run in Live Google Gemini Mode

Copy `.env.example` to `.env` (or export `GEMINI_API_KEY` in your shell) and run without `--mock`:

```bash
cp .env.example .env
export GEMINI_API_KEY="your-gemini-api-key"
python examples/run_errand_pr_triage.py
python examples/run_guardrail_marketplace.py
python examples/run_resampler_meal_planner.py
python examples/run_voter_soc_triage.py
python examples/run_retriever_logistics.py
python examples/run_dpr_sre_postmortem.py
python examples/run_router_deal_desk.py
```

### 4. Run the Test Suite

```bash
pytest
```

---

## Architecture Overview

The codebase follows a layered **Ports & Adapters (Hexagonal)** design:

- `src/adp_patterns/core/`: Universal Agent Flow Diagram abstractions (`Element`, `IntelligentElement`), the `LLMClient` protocol, immutable request/response models, error hierarchy, `AppConfig.load()`, `LLMClientFactory`, `MockLLMClient`, and `GeminiLLMClient`.
- `src/adp_patterns/patterns/<pattern>/`: Self-contained pattern implementations, variants, domain Pydantic models, and scenario pipelines.
- `examples/`: Runnable end-to-end CLI demonstrations for each pattern.
- `tests/`: Fast, deterministic unit and integration test suites.

See the full system design, Mermaid diagrams, and ADRs in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## MEAP v2 Pattern Roadmap (Chapters 3-9)

| # | Chapter | Pattern | Package | Industry Scenario | Guide | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Ch 3 | **Errand** | `src/adp_patterns/patterns/errand/` | Automated Pull Request Triage & Customer Release Notes Pipeline | [01-errand.md](docs/guides/01-errand.md) | Implemented |
| 2 | Ch 4 | **Guardrail** | `src/adp_patterns/patterns/guardrail/` | Seller Listing & Promotional Claim Compliance Gatekeeper | [02-guardrail.md](docs/guides/02-guardrail.md) | Implemented |
| 3 | Ch 5 | **Resampler** | `src/adp_patterns/patterns/resampler/` | Allergen-Safe Meal Plan & Nutritional Constraint Optimizer | [03-resampler.md](docs/guides/03-resampler.md) | Implemented |
| 4 | Ch 6 | **Voter** | `src/adp_patterns/patterns/voter/` | Multi-Analyst Threat Alert Severity & Containment Consensus | [04-voter.md](docs/guides/04-voter.md) | Implemented |
| 5 | Ch 7 | **Retriever** | `src/adp_patterns/patterns/retriever/` | Customs HS-Code Classification & Freight Disruption Advisory | [05-retriever.md](docs/guides/05-retriever.md) | Implemented |
| 6 | Ch 8 | **Decompose-Process-Recompose (DPR)** | `src/adp_patterns/patterns/dpr/` | Distributed Microservices Outage Postmortem & Telemetry Synthesizer | [06-decompose-process-recompose.md](docs/guides/06-decompose-process-recompose.md) | Implemented |
| 7 | Ch 9 | **Router** | `src/adp_patterns/patterns/router/` | Inbound RFP & Procurement Request Dispatcher | [07-router.md](docs/guides/07-router.md) | Implemented |
