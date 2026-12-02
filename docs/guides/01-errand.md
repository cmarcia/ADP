# Pattern 01: The Errand Pattern — Breaking Complex Agent Workflows Into Focused Units

*Based on Chapter 3 of Agent Design Patterns (Peter Belcak, Manning MEAP v2) — demonstrated with an original DevOps / Software Engineering scenario.*

---

## 1. The Problem: Why Monolithic Prompts Fail in Production

When engineering teams build their first LLM-powered workflow, they almost always start with a single monolithic prompt. Imagine asking one LLM call to inspect a 400-line pull request diff, read a 35-comment GitHub review thread, perform a security audit, classify breaking changes, write a customer-facing changelog entry, and verify that the changelog does not hallucinate features.

In production, monolithic prompts fail in four predictable ways:

1. **Context Bloat & Attention Dilution**: Combining raw code diffs, noisy Slack/GitHub banter, security checklists, and brand style guides into a single context window causes "lost-in-the-middle" degradation. Critical security signals get drowned out by bikeshedding comments.
2. **Competing Objectives & Persona Drift**: Asking a single generation pass to be simultaneously a paranoid security auditor and an upbeat product marketer produces bland, compromised results on both fronts.
3. **Contaminated Downstream Context**: Intermediate scratchpads, verbose chain-of-thought reasoning, and raw thread noise bleed into final customer-facing outputs.
4. **Untestable & Fragile Workflows**: When a monolithic prompt starts hallucinating release notes, you cannot tell whether the extraction, the summarization, or the tone rewrite broke—and tweaking one instruction silently regresses the others.

The **Errand** pattern solves this by decomposing a complex cognitive workflow into small, isolated, single-purpose units of work.

---

## 2. How the Errand Pattern Works

An **Errand** is a self-contained processing unit that encapsulates one or more **Intelligent Elements** (stateless LLM calls) followed by an optional **deterministic reconciliation procedure**. It accepts a strictly typed input, executes its internal subtasks (in parallel whenever independent), reconciles the results in deterministic code, and returns a clean, compact output—**discarding all intermediate reasoning, prompts, and raw traces** at its boundary.

```mermaid
flowchart LR
    Input["Typed Input (e.g., PullRequestInput)"] --> FanOut["Errand Boundary"]

    subgraph ErrandUnit["Errand (Isolated Stateless Unit)"]
        FanOut --> IE1["Intelligent Element 1 (Focused Prompt)"]
        FanOut --> IE2["Intelligent Element 2 (Focused Prompt)"]
        FanOut --> IE3["Intelligent Element N (Focused Prompt)"]

        IE1 --> Reconcile["Deterministic Reconciliation Procedure"]
        IE2 --> Reconcile
        IE3 --> Reconcile
        Reconcile -.-> Discard["Discard Intermediate Prompts & Scratchpads"]
    end

    Reconcile --> Output["Clean Typed Output (Pydantic Model / Str)"]
```

### The Five Core Properties of an Errand

| Property | What It Means | Engineering Benefit |
| :--- | :--- | :--- |
| **1. Unifunctionality** | Each errand performs exactly one well-defined cognitive job (e.g., extract metadata, review security, polish tone). | Prompts stay short, crisp, and easy to optimize without side effects. |
| **2. Unidirectionality** | Data flows strictly forward in a directed acyclic graph (DAG)—no open-ended conversational back-and-forth inside the unit. | Predictable latency bounds, deterministic control flow, and zero infinite loops. |
| **3. Discarding Intermediate Results** | Raw LLM prompts, scratchpad reasoning, and verbose intermediate artifacts are dropped once the errand finishes. | Prevents context bloat from compounding across multi-stage pipelines. |
| **4. Functional Purity** | An errand is stateless: its output depends solely on its explicit input and configuration, with no hidden session history. | Enables parallel execution (`asyncio.gather`), caching, and deterministic unit testing. |
| **5. Simplicity** | Every errand has a small surface area—one clear input type, one output schema, and one testable contract. | Any engineer can read, debug, or swap an individual errand in minutes. |

---

## 3. Architectural Tradeoffs

Adopting the Errand pattern is a deliberate engineering tradeoff—not a free lunch.

### What You Gain

- **Higher Capability & Accuracy**: Focused prompts with strict Pydantic v2 output schemas consistently outperform mega-prompts, even on smaller, faster models like `gemini-2.5-flash`.
- **Reliability & Fault Isolation**: Schema validation (`StructuredOutputError`) and deterministic reconciliation catch bad outputs at the exact stage where they occur.
- **Native Concurrency**: Independent errands run simultaneously via `asyncio.gather`, keeping end-to-end wall-clock latency close to the slowest single subtask rather than the sum of all subtasks.
- **Unit Testability**: Every errand can be tested in isolation against `MockLLMClient` with zero API cost.

### What It Costs (and How to Mitigate It)

- **Token Overhead**: Passing shared context (such as a PR diff) into two separate errands (e.g., metadata extraction and security review) consumes more input tokens than a single combined call.
  - *Mitigation*: Use **provider prompt/prefix caching** for repeated static context blocks, and apply a **Compaction Errand** early in the pipeline so downstream steps consume compact digests instead of raw transcripts.
- **Sequential Latency on Chained Stages**: Decorator-style editing passes and post-generation reflection checks execute sequentially, adding network round-trips.
  - *Mitigation*: Keep chained editing passes concise (low `max_output_tokens`), use fast Flash-tier models for verification/editing errands, and parallelize everything that does not have a strict data dependency.

---

## 4. Real-World Scenario: Automated PR Triage & Customer Release Notes Pipeline

To see all facets of the Errand pattern working together, we model a realistic **DevOps / Software Engineering** workflow: an automated pipeline triggered when a pull request is prepared for release.

### The Input (`PullRequestInput`)

When a PR is ready for release triage, the pipeline receives:
- `pr_number`, `title`, `author`, and `description`
- `diff`: The raw unified git diff touching API handlers, authentication middleware, or database queries
- `review_comments`: A noisy, multi-developer review thread full of nitpicks, side discussions, and buried architectural decisions

### The End-to-End Pipeline Architecture

Our `PRTriagePipeline` (`src/adp_patterns/patterns/errand/pr_triage_pipeline.py`) composes the **Core `Errand`** together with **all five Chapter 3 variants** in three clean stages:

```mermaid
flowchart TD
    PR["PullRequestInput (Title, Raw Git Diff, Noisy Review Thread)"] --> Stage1

    subgraph Stage1["Stage 1: Core Errand (Parallel Fan-Out + Deterministic Reconciliation)"]
        SE["StructuredExtractionErrand (Diff -> PullRequestMetadata)"]
        PE["PersonaErrand (Security & Prod Readiness -> PersonaReview)"]
        CE["CompactionErrand (Noisy Thread -> CompactionDigest)"]
        REC["Deterministic Reconciliation (Risk Rollup + Draft Changelog Seed)"]

        SE --> REC
        PE --> REC
        CE --> REC
    end

    REC --> Stage2

    subgraph Stage2["Stage 2: EditingPipeline (Chained Decorator-Style EditingErrands)"]
        ED1["EditingErrand 1 (Engineering Jargon -> Customer-Friendly Value)"]
        ED2["EditingErrand 2 (Customer Draft -> Brand & Compliance Polish)"]
        ED1 --> ED2
    end

    ED2 --> Stage3

    subgraph Stage3["Stage 3: ReflectionErrand (Binary Faithfulness Gate)"]
        REF["ReflectionErrand (Polished Note vs. Verified Metadata + Digest)"]
        VERDICT["ReflectionVerdict (passed: bool, issues, rationale)"]
        REF --> VERDICT
    end

    VERDICT --> Report["PRTriageReport (Triage Status, Findings, Verified Release Note)"]
```

---

## 5. Deep Dive: Core Errand & All Five Chapter 3 Variants

Every variant below is implemented as a dedicated, single-class module in `src/adp_patterns/patterns/errand/`.

### 5.1 Core `Errand` (`errand.py`)

The foundational `Errand[InputT, OutputT]` runs an arbitrary sequence of independent subtasks concurrently via `asyncio.gather` and feeds their typed outputs into a pure deterministic `reconcile(input_data, results)` function.

- **In the PR Pipeline**: Stage 1 fans out `StructuredExtractionErrand`, `PersonaErrand`, and `CompactionErrand` in parallel over the same `PullRequestInput`. The deterministic reconciliation function computes the overall `RiskLevel`, determines whether merge/release is blocked by security findings, and builds a clean, compact technical seed for Stage 2—discarding the raw diff and noisy review thread so Stage 2 never sees them.

### 5.2 Variant 1: `StructuredExtractionErrand` (`structured_extraction_errand.py`)

Converts messy, unstructured text into a validated Pydantic v2 schema using native structured outputs (`response_schema`).

- **In the PR Pipeline**: Parses the raw git diff and PR description into `PullRequestMetadata`:
  - `change_type` (`feature`, `bugfix`, `security`, `refactor`, `chore`)
  - `affected_components` (e.g., `["auth-middleware", "webhook-dispatcher"]`)
  - `breaking_change` (`bool`)
  - `migration_required` (`bool`)
  - `technical_summary` (`str`)
- **Why it works**: Downstream code branches on strongly typed booleans and enums rather than fragile regex matching over free-form LLM prose.

### 5.3 Variant 2: `PersonaErrand` (`persona_errand.py`)

Anchors an Intelligent Element in a specialized professional persona with explicit domain priorities and evaluation criteria, producing a structured `PersonaReview`.

- **In the PR Pipeline**: Adopts the persona of a **Principal Application Security & Production Readiness Engineer**. Focusing exclusively on the git diff, it emits a `PersonaReview` containing `risk_level` (`low` / `medium` / `high` / `critical`), concrete `findings`, `blocking_issues`, and a merge `recommendation`.
- **Why it works**: Separating the security persona from the release-note writer eliminates persona drift and ensures critical vulnerabilities (such as missing rate limits or unsafe token logging) are never softened for marketing polish.

### 5.4 Variant 3: `CompactionErrand` (`compaction_errand.py`)

Distills high-noise, multi-turn text (chat logs, incident timelines, PR comment threads) into a dense, structured `CompactionDigest` (`decisions`, `open_questions`, `action_items`, `summary`).

- **In the PR Pipeline**: Compresses a 15-message PR review thread containing formatting nitpicks, off-topic jokes, and one crucial backward-compatibility decision into a 4-line structured digest.
- **Why it works**: Downstream stages receive 100% of the engineering signal at roughly 15% of the token count, directly illustrating the **Discarding Intermediate Results** property.

### 5.5 Variant 4: `EditingErrand` & `EditingPipeline` (`editing_errand.py`, `editing_pipeline.py`)

Implements single-purpose, decorator-style text transformations that can be composed sequentially via `EditingPipeline`. Each `EditingErrand` applies exactly one editorial lens and returns the transformed string.

- **In the PR Pipeline**: Chains two focused editing passes over the reconciled technical summary:
  1. **Pass 1 (`jargon_to_customer_editor`)**: Translates internal engineering terminology (e.g., "HMAC-SHA256 replay window enforced via Redis TTL") into clear customer-facing value ("Webhook deliveries now include built-in replay protection for stronger integration security").
  2. **Pass 2 (`brand_compliance_editor`)**: Enforces release-note style rules—active voice, concise bullet formatting, no internal codenames, and no unverified SLA guarantees.
- **Why it works**: Editing rules stay modular. If Legal updates a compliance rule next quarter, you update Pass 2 without touching Pass 1.

### 5.6 Variant 5: `ReflectionErrand` (`reflection_errand.py`)

A dedicated binary **pass/fail verifier** that evaluates a candidate artifact against ground-truth source context and explicit acceptance criteria, returning a `ReflectionVerdict(passed: bool, issues: list[str], rationale: str)`.

- **In the PR Pipeline**: Compares the final polished customer release note against the verified `PullRequestMetadata` and `CompactionDigest`. It checks for:
  - Fabricated capabilities not present in the diff
  - Omitted breaking-change warnings when `breaking_change=True`
  - Leaked internal identifiers or unsubstantiated performance claims
- **Why it works**: Separating generation from verification catches subtle hallucinations introduced during marketing/brand polishing before notes are published to customers.

---

## 6. How to Run

The repository works out-of-the-box with **zero API key required** via deterministic Mock/Demo mode, and seamlessly switches to live Google Gemini (`gemini-2.5-flash` via `google-genai`) when `GEMINI_API_KEY` is configured.

### Prerequisites & Installation

```bash
# Create a virtual environment (Python 3.12+)
python3 -m venv .venv
source .venv/bin/activate

# Install the package with dev dependencies
pip install -e ".[dev]"
```

### Option A: Zero-Cost Offline Demo Mode (Default When No API Key Is Set)

```bash
# Auto-detects missing GEMINI_API_KEY and runs deterministic MockLLMClient
python examples/run_errand_pr_triage.py

# Or explicitly force mock mode even if GEMINI_API_KEY is set
python examples/run_errand_pr_triage.py --mock
```

### Option B: Live Google Gemini Mode

```bash
export GEMINI_API_KEY="your-gemini-api-key"
python examples/run_errand_pr_triage.py
```

### Running the Test Suite

```bash
pytest
```

All tests execute deterministically against `MockLLMClient` and verify:
- Concurrent execution of parallel subtasks inside `Errand`
- Strict Pydantic v2 schema validation across all variants
- Sequential transformation order in `EditingPipeline`
- Binary pass/fail gating in `ReflectionErrand`
- Full end-to-end execution of `PRTriagePipeline`
