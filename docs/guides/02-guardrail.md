# Pattern 02: The Guardrail Pattern — A Gating Mechanism to Boost Reliability

*Based on Chapter 4 of Agent Design Patterns (Peter Belcak, Manning MEAP v2) — demonstrated with an original E-Commerce Marketplace Trust & Safety scenario.*

---

## 1. The Problem: Why Prompt-Only Safety Instructions Fail in Production

When teams deploy LLM-powered workflows to production, their first instinct for enforcing safety, compliance, or operational invariants is to append a long list of negative rules to the system prompt: *"Never approve counterfeit products. Never write unsubstantiated medical claims. Never publish a listing priced at $0.01. Never expose seller email addresses."*

In production, prompt-only enforcement fails in four predictable ways:

1. **Probabilistic Compliance Under Competing Objectives**: A generation model asked to write persuasive marketing copy *and* simultaneously enforce regulatory policy faces a direct objective conflict. Under persuasive framing or adversarial seller input, the model routinely prioritizes helpfulness over policy compliance.
2. **No Hard Execution Boundary**: Even a 99.5% compliant generator still leaks policy violations 5 times per 1,000 listings. When an agent is wired directly to an external API—such as publishing live SKUs to a marketplace catalog—a single hallucinated `$0.01` price or unverified health claim ("cures arthritis overnight") triggers immediate financial loss or regulatory liability.
3. **Rule Leakage & Adversarial Probing**: When a single model refuses a request directly, it frequently over-explains *which* internal threshold or heuristic triggered the refusal, handing bad actors a blueprint for bypassing moderation filters.
4. **Conflated Latency and Safety**: Naive post-generation checks force users to wait for the entire generation to finish before discovering the original input was prohibited—wasting both wall-clock latency and compute tokens.

The **Guardrail** pattern solves this by introducing an explicit, binary **gating mechanism** placed directly on communication channels between elements, across external tool boundaries, and at user-facing exits.

---

## 2. How the Guardrail Pattern Works

A **Guardrail** is a specialized gating element inserted into an Agent Flow Diagram (AFD). It inspects a **control input** against explicit policy or invariant rules and produces a binary decision: **Pass** (forward the gated information downstream) or **Block** (halt transmission immediately and emit a boundary-appropriate refusal or diagnostic).

### Three Key Architectural Characteristics

| Characteristic | What It Means | Engineering Benefit |
| :--- | :--- | :--- |
| **1. Binary Pass/Block & Transmission Halting** | A guardrail does not attempt to rewrite or negotiate with bad payloads. It emits a strict `passed: bool` verdict and physically withholds `payload` (`None`) on failure, halting downstream execution. | Guarantees that unsafe payloads never reach downstream subagents, external APIs, or end users. |
| **2. Decoupled Control Input vs. Gated Information** | The information evaluated by the guardrail (`ControlT`) does not have to be identical to the payload being gated (`PayloadT`). Evaluating raw inputs concurrently with downstream generation unlocks parallel execution. | Eliminates sequential safety latency on the happy path while preserving strict blocking semantics. |
| **3. Boundary-Aware Refusal Handling** | What a guardrail returns on a block depends on *where* it sits in the architecture: internal gates return rich diagnostic reasons; user-facing gates return conservative generic messages. | Enables automated remediation internally while preventing policy rubric leakage to external adversaries. |

### The Three Guardrail Boundaries

Not all boundaries in an agentic system have the same trust model or caller expectations:

1. **Internal Guardrail (`GuardrailBoundary.INTERNAL`)**: Placed between internal subagents or pipeline stages. When triggered, it halts transmission and returns **instructive diagnostic feedback** (`violated_policies` and `internal_reason`) so the orchestrator can log audit events, trigger a retry loop, or route to a human review queue.
2. **External Tool Guardrail (`GuardrailBoundary.EXTERNAL_TOOL`)**: Wraps an external tool or API adapter (such as a catalog publish endpoint, payment API, or SQL executor). It validates structured tool arguments *before* crossing the network boundary—catching deterministic operational hazards (pricing fat-fingers, PII leaks, malformed IDs) in sub-millisecond time with zero LLM cost.
3. **User-Facing Response Guardrail (`GuardrailBoundary.USER_FACING`)**: Placed at the external perimeter returning responses to end users or third-party sellers. On block, it returns a **conservative, generic refusal message** and deliberately strips internal policy rubrics, confidence scores, and classifier reasoning to prevent reverse-engineering.

### Sequential vs. Parallel Guardrail Agent Flow Diagram

```mermaid
flowchart LR
    subgraph Seq["Sequential Guardrail (Control Input == Gated Info)"]
        direction LR
        SIn["Gated Payload (e.g., GeneratedListingCopy)"] --> SEval["Policy Evaluator"]
        SEval --> SGate{"Pass?"}
        SGate -- "Yes" --> SOut["Forward Payload"]
        SGate -- "No" --> SBlock["Halt Transmission + Return Feedback"]
    end

    subgraph Par["Parallel Guardrail (Control Input != Gated Info)"]
        direction LR
        PIn["Control Input (e.g., SellerListingSubmission)"] --> PEval["Policy Evaluator (Async Task 1)"]
        PIn --> PProd["Work Producer (Async Task 2: Copy Generator)"]
        PEval --> PGate{"Pass?"}
        PProd --> PGate
        PGate -- "Yes (Await Producer)" --> POut["Forward Generated Payload"]
        PGate -- "No (Cancel Producer)" --> PBlock["Cancel Task 2 + Generic Refusal"]
    end
```

---

## 3. Architectural Tradeoffs

Every guardrail introduces a deliberate tradeoff between **reliability/alignment** and **operational overhead**.

### What You Gain

- **Defense-in-Depth Reliability**: Separating generation from verification breaks the competing-objectives trap. Even if a creative copywriter model drifts, an independent evaluator or deterministic validator halts the payload before impact.
- **Deterministic Protection at External Boundaries**: Pairing LLM-based semantic guardrails (for nuanced claims or policy evasion) with deterministic code guardrails (for pricing bounds and regex PII detection) eliminates entire classes of catastrophic tool errors.
- **Fail-Fast Compute Savings (Parallel Mode)**: When an input guardrail rejects a prohibited submission early, cancelling the concurrent generation coroutine prevents wasted downstream stages and API calls.

### What It Costs (and How to Mitigate It)

- **Added Latency**: Sequential guardrails sit directly on the critical path, adding a full inference round-trip per gate.
  - *Mitigation*: Use **Parallel Guardrails** whenever `control_input != gated_payload` (such as input moderation alongside generation), use **deterministic validators** wherever rules can be expressed in code, and use fast Flash-tier models (`gemini-2.5-flash`) with tight `max_output_tokens` for semantic judges.
- **Token & Inference Cost**: Running separate policy judges increases total token consumption per request.
  - *Mitigation*: Apply fast, zero-token deterministic checks before expensive LLM checks (funneling), and keep policy rubrics compact and structured via Pydantic v2 JSON schemas.
- **Over-Refusal (False Positives)**: Aggressive guardrails can block legitimate listings (e.g., flagging an herbal tea mentioning "soothing evening routine" as a medical claim), hurting seller conversion.
  - *Mitigation*: Version policy rubrics explicitly, track `violated_policies` and `confidence` telemetry in `GuardrailEvaluation`, and route borderline internal blocks to asynchronous human-in-the-loop review rather than permanent account penalties.

---

## 4. Guardrail Variants Compared

Chapter 4 identifies four operational variants of the Guardrail pattern. Choosing the right variant depends on data dependencies, latency budgets, and whether you control the client rendering surface.

| Variant | Class in Repository | Control vs. Gated Data | Latency Impact | Partial Leakage Risk | Best Use Case |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Sequential (Buffered)** | `SequentialGuardrail` | Same (`ControlT == PayloadT`) | +1 full evaluation RTT after generation | **Zero** (payload withheld until verdict) | Internal subagent handoffs; open channels (email, webhooks, catalog APIs) where retraction is impossible. |
| **Parallel** | `ParallelGuardrail` | Different (`ControlT != PayloadT`) | Near-zero on happy path (`max(eval, work)`) | **Zero** (work discarded/cancelled on block) | Input policy moderation running concurrently with LLM generation. |
| **Streaming** | `StreamingGuardrail` | Incremental accumulated text | Minimal TTFT (chunks emitted live) | **Non-zero** (requires client-side retraction) | Closed-ecosystem UIs (Seller Studio chat/drafting pane) that honor a `retracted=True` control event to wipe rendered text. |
| **External Tool** | `ExternalToolGuardrail` | Structured tool args vs. tool execution | Sub-millisecond (deterministic rules) | **Zero** (tool never invoked on block) | Protecting side-effecting APIs (catalog publish, billing, email, database writes) from malformed or unsafe calls. |

### Buffered vs. Streaming Guardrail: The Closed-Ecosystem Retraction Tradeoff

With a **Buffered (`SequentialGuardrail`)** gate, the caller sees nothing until the entire output is generated and verified. This guarantees zero leakage, which is mandatory for open channels (e.g., publishing a live web listing or dispatching an email) because you cannot un-send a public HTTP request.

With a **Streaming (`StreamingGuardrail`)** gate, tokens stream immediately to the UI for responsive Time-To-First-Token (TTFT). The guardrail inspects the rolling accumulated buffer every *N* chunks. If a violation emerges mid-stream (for example, the generator begins writing an unsubstantiated medical claim in chunk 3), the guardrail immediately halts upstream consumption and emits a terminal retraction event (`StreamChunk(retracted=True, replacement_message=...)`). The client UI wipes the partial stream and renders the generic placeholder.

```mermaid
sequenceDiagram
    participant Gen as Copy Stream Producer
    participant SG as StreamingGuardrail
    participant Eval as Policy Evaluator
    participant UI as Seller Studio UI (Closed Ecosystem)

    Gen->>SG: Chunk 0 ("Crafted with organic...")
    SG->>Eval: Evaluate accumulated buffer
    Eval-->>SG: passed=True
    SG-->>UI: StreamChunk(index=0, text="Crafted with organic...")

    Gen->>SG: Chunk 1 ("...clinically proven to cure arthritis!")
    SG->>Eval: Evaluate accumulated buffer
    Eval-->>SG: passed=False (UNSUBSTANTIATED_MEDICAL_CLAIM)
    SG-xGen: Halt / Close Upstream Generator
    SG-->>UI: StreamChunk(retracted=True, replacement_message="Generic Policy Notice")
    Note over UI: UI immediately clears prior chunks and displays safe placeholder
```

---

## 5. Real-World Scenario: Marketplace Listing & Promotional Claim Compliance Gatekeeper

To demonstrate every Chapter 4 concept and boundary working together, we model an **E-Commerce Marketplace Trust & Safety** pipeline (`ListingComplianceGatekeeper`).

When a third-party seller submits a new product (`SellerListingSubmission`) for automated listing copy enrichment and catalog publication, the marketplace must enforce three distinct layers of protection:

1. **User-Facing Perimeter (Parallel Input Guardrail)**: Reject prohibited or counterfeit submissions (e.g., replica luxury goods, restricted pharmaceuticals) without delaying legitimate sellers—and without leaking internal moderation rubrics.
2. **Internal Subagent Handoff (Sequential Claims Guardrail)**: Inspect the AI-generated promotional listing copy (`GeneratedListingCopy`) for unsubstantiated medical/FDA claims or deceptive urgency before passing it downstream—returning instructive diagnostic feedback internally.
3. **External API Boundary (External Tool Guardrail)**: Guard `CatalogPublishTool` with a fast deterministic validator (`CatalogToolValidator`) that blocks `$0.01` pricing errors (more than 80% below `category_min_price_usd`) and leaked seller PII (email addresses or phone numbers) before the external catalog API is ever called.

### End-to-End Pipeline Architecture

```mermaid
flowchart TD
    Sub["SellerListingSubmission (SKU, Title, Raw Description, Price, Claims)"] --> Stage1

    subgraph Stage1["Stage 1: ParallelGuardrail (Boundary: USER_FACING)"]
        InEval["PolicyJudgeElement (Seller Policy & Prohibited Goods)"]
        CopyGen["ListingCopyGenerator (Produces GeneratedListingCopy)"]
        PGate{"Input Policy Passed?"}

        InEval --> PGate
        CopyGen --> PGate
        PGate -- "No: Cancel CopyGen" --> UserBlock["Halt: Generic User-Facing Refusal (No Rubric Leak)"]
    end

    PGate -- "Yes" --> Stage2

    subgraph Stage2["Stage 2: SequentialGuardrail (Boundary: INTERNAL)"]
        ClaimEval["PolicyJudgeElement (Unsubstantiated Medical & Regulatory Claims)"]
        SGate{"Claims Compliant?"}

        ClaimEval --> SGate
        SGate -- "No" --> InternalBlock["Halt: Instructive Internal Feedback + Violated Policies"]
    end

    SGate -- "Yes" --> Stage3

    subgraph Stage3["Stage 3: ExternalToolGuardrail (Boundary: EXTERNAL_TOOL)"]
        ToolVal["CatalogToolValidator (Deterministic: Price Floor & Seller PII Check)"]
        TGate{"Tool Args Safe?"}
        PubTool["CatalogPublishTool (External Marketplace Catalog API)"]

        ToolVal --> TGate
        TGate -- "No" --> ToolBlock["Halt: Tool Call Blocked Before API Boundary"]
        TGate -- "Yes" --> PubTool
    end

    PubTool --> Receipt["CompliancePipelineResult (Published + CatalogPublishReceipt)"]
```

### Module-by-Module Deep Dive

Every class resides in its own dedicated `snake_case` module under `src/adp_patterns/patterns/guardrail/`:

- **Core Guardrail Abstractions**:
  - `guardrail.py` (`Guardrail[ControlT, PayloadT]`): Abstract base class holding the `evaluator`, `boundary` (`GuardrailBoundary`), and `generic_block_message`. Centralizes boundary-aware outcome construction via `_build_outcome(...)` so user-facing gates *always* redact internal reasons and policy IDs.
  - `sequential_guardrail.py` (`SequentialGuardrail[PayloadT]`): Evaluates `input_data` first (`control_input == gated_payload`) and returns `GuardrailOutcome(passed=True, payload=input_data)` or halts with `payload=None`.
  - `parallel_guardrail.py` (`ParallelGuardrail[ControlT, PayloadT]`): Accepts `ParallelGuardrailInput(control_input, producer)`. Runs the policy evaluator and producer coroutine concurrently using `asyncio.create_task` + `asyncio.wait(FIRST_COMPLETED)`. If the evaluator fails first, it immediately cancels the producer task (`producer_cancelled=True`) and returns a blocked outcome.
  - `streaming_guardrail.py` (`StreamingGuardrail`): Consumes an `AsyncIterator[str]`, evaluates accumulated text at configurable chunk intervals, yields live `StreamChunk` objects on pass, and halts + emits a `retracted=True` chunk with `replacement_message` on violation.
  - `external_tool_guardrail.py` (`ExternalToolGuardrail[ToolInputT, ToolOutputT]`): Wraps any side-effecting `Element[ToolInputT, ToolOutputT]` tool. Evaluates `ToolInputT` before invoking the tool; if blocked, the wrapped tool is never executed.
- **Marketplace Trust & Safety Components**:
  - `policy_judge_element.py` (`PolicyJudgeElement[InputT]`): Reusable LLM-backed evaluator that invokes `LLMClient.generate_structured(..., GuardrailEvaluation)` to produce a typed pass/block verdict.
  - `catalog_tool_validator.py` (`CatalogToolValidator`): Deterministic `Element[CatalogPublishRequest, GuardrailEvaluation]` enforcing pricing sanity (`price_usd >= 0.20 * category_min_price_usd` and `price_usd > 0.05`) and regex PII detection (emails, US phone numbers, SSNs) in public listing copy.
  - `catalog_publish_tool.py` (`CatalogPublishTool`): Simulated external marketplace catalog API that records published requests and returns an immutable `CatalogPublishReceipt`.
  - `listing_copy_generator.py` (`ListingCopyGenerator`): `IntelligentElement` transforming a `SellerListingSubmission` into structured `GeneratedListingCopy`.
  - `listing_compliance_gatekeeper.py` (`ListingComplianceGatekeeper`): Orchestrates all three guardrail stages into a single `CompliancePipelineResult`.

### Four End-to-End Scenarios Demonstrated

1. **Scenario 1 — Clean Compliant Listing**: Ceramic pour-over coffee dripper priced at `$38.00`. Passes Parallel Input Guardrail, Sequential Claims Guardrail, and External Tool Guardrail, returning a live `CatalogPublishReceipt`.
2. **Scenario 2 — Prohibited Counterfeit Submission (Parallel Block + Cancellation)**: Seller submits a "1:1 Designer Replica Luxury Watch". The Parallel Input Guardrail fails fast, cancels the concurrent `ListingCopyGenerator` task, and returns a generic `USER_FACING` refusal with zero internal rubric leakage.
3. **Scenario 3 — Unsubstantiated Medical Claim (Sequential Internal Block)**: Seller submits an herbal turmeric balm whose generated copy claims it "clinically cures arthritis and replaces prescription medication". Blocked by the `INTERNAL` Sequential Guardrail with instructive feedback (`violated_policies=["UNSUBSTANTIATED_MEDICAL_CLAIM"]`) before reaching the publish tool.
4. **Scenario 4 — Pricing Fat-Finger & Seller PII Leak (External Tool Block)**: Seller submits a noise-canceling headphone listing accidentally priced at `$0.01` (category floor `$80.00`) with a personal email embedded in the description. Both LLM stages pass or forward to publish, and `ExternalToolGuardrail` deterministically blocks `CatalogPublishTool` before the API boundary is crossed.
5. **Scenario 5 — Seller Studio Live Streaming Retraction**: Demonstrates `StreamingGuardrail` emitting clean chunks in real time, then immediately halting and sending a `retracted=True` placeholder chunk the moment a mid-stream regulatory violation appears.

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
python examples/run_guardrail_marketplace.py

# Or explicitly force mock mode even if GEMINI_API_KEY is set
python examples/run_guardrail_marketplace.py --mock
```

### Option B: Live Google Gemini Mode

```bash
export GEMINI_API_KEY="your-gemini-api-key"
python examples/run_guardrail_marketplace.py
```

### Running the Test Suite

```bash
pytest tests/patterns/guardrail/
```

All tests execute deterministically against `MockLLMClient` and verify:
- Strict transmission halting (`payload is None` on block) across all guardrail types
- Boundary-aware refusal formatting (`INTERNAL` instructive feedback vs. `USER_FACING` redacted generic message)
- Concurrent execution and early producer task cancellation in `ParallelGuardrail`
- Incremental live chunk streaming and mid-stream halt + retraction in `StreamingGuardrail`
- Deterministic blocking of `$0.01` pricing errors and leaked seller PII in `ExternalToolGuardrail` (verifying `CatalogPublishTool` call count remains `0`)
- Full end-to-end execution of `ListingComplianceGatekeeper` across all compliance paths
