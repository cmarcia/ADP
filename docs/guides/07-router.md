# Pattern 07: The Router Pattern — Classifying and Dispatching

*Based on Chapter 9 of Agent Design Patterns (Peter Belcak, Manning MEAP v2) — demonstrated with an original Enterprise SaaS RevOps / Deal Desk scenario.*

---

## 1. The Problem: Why Monolithic Generalist Agents Degrade at Scale

As an AI system expands from a single narrow workflow to an enterprise platform serving multiple departments, teams frequently try to bolt every prompt instruction, policy document, and tool definition onto a single "do-everything" generalist agent. In an **Enterprise SaaS Revenue Operations (RevOps) / Deal Desk** handling inbound RFPs and enterprise procurement questionnaires, a monolithic generalist agent fails along three predictable axes:

1. **Tool Choice Overload**: Giving one agent simultaneous access to CPQ discount calculators, SOC 2 / ISO 27001 evidence repositories, legal MSA redline clauses, and VPC peering architecture templates bloats the tool schema context. As tool definitions grow past a handful of domains, function-calling accuracy drops and the model invokes the wrong tools or hallucinates parameter values.
2. **Knowledge Cross-Contamination**: Mixing commercial pricing rules (multi-year ARR ramp guardrails, margin floors) with legal indemnification clauses and InfoSec compliance policies inside a single system prompt causes instructions to bleed across domains. A pricing analyst prompt starts hedging with legal disclaimers, or a security attestation cites unapproved commercial SLA credits.
3. **Absence of Specialization**: Every department in a Deal Desk requires a distinct persona, reasoning temperature, model tier, and compliance boundary. A monolithic agent cannot simultaneously optimize for concise deterministic pricing policy enforcement, conservative legal risk review, and deep technical architecture guidance.

The **Router** pattern solves this structurally: **place a lightweight, focused classification element (`selector`) at the entry boundary to inspect the incoming request and dispatch it cleanly to the single best specialist sub-agent—or a targeted subset of specialists—while keeping each specialist small, isolated, and sharply tuned to its domain**.

---

## 2. How the Router Pattern Works

A canonical `Router[InputT, OutputT]` consists of two collaborating components wrapped behind the universal `Element` interface:

1. **Selector (`selector: Element[InputT, RouteDecision]`)**: A fast, focused classifier (LLM-backed or deterministic) that reads the inbound request and emits a structured `RouteDecision` naming the `target_key`, `confidence`, and `rationale`.
2. **Specialist Registry (`sub_agents: Mapping[str, Element[InputT, OutputT]]`)**: A keyed dictionary of isolated specialist agents (or nested routers). The router looks up `decision.target_key`, dispatches the original input unmodified to the matching specialist, and returns a typed `RoutedResponse[OutputT]` containing both the specialist's output and the routing audit trace (`route_path`, `decision`, `used_fallback`).

If the selector emits an unrecognized key, the router either dispatches to an explicitly configured `fallback_key` (marking `used_fallback=True`) or fails fast by raising `UnknownRouteError(ADPError)`.

### Four Key Architectural Characteristics

| Characteristic | What It Means | Engineering Benefit |
| :--- | :--- | :--- |
| **1. Input Forwarding** | The router passes the original `InputT` payload (`RFPRequest`) directly to the selected specialist without paraphrasing, summarizing, or mutating it. | Eliminates lossy telephone-game distortions; specialists always reason over the exact source facts submitted by the customer or account executive. |
| **2. Output Forwarding** | The selected specialist's `OutputT` (`SpecialistResponse`) is returned directly inside `RoutedResponse.output` without an unnecessary post-processing rewrite by the router. | Preserves specialist fidelity, avoids extra LLM latency, and keeps the router thin and stateless. |
| **3. Interface Generality** | Every `Router`, `MultiLayeredRouter`, and leaf specialist implements `Element[InputT, OutputT]` (or `RoutedResponse[OutputT]`). | Routers and specialists are drop-in interchangeable, enabling arbitrary composition such as hierarchical trees (`MultiLayeredRouter`), guardrail wrapping, and pipeline chaining. |
| **4. Constraint Preference Choice** | The selector's routing objective is not limited to topic matching—it can encode cost budgets, latency SLAs, load targets, or security clearance rules. | Lets architects govern *which* model tier, compute pool, or privilege zone handles each request from a single centralized decision point. |

### Four Primary Uses of Routing in Production

| Primary Use | Mechanism | Enterprise SaaS Deal Desk Example |
| :--- | :--- | :--- |
| **1. Domain Triage** | Route by subject matter so each specialist carries only its own domain prompt, RAG index, and toolset. | Dispatching SOC 2 attestations to `security_questionnaire`, MSA liability redlines to `legal_msa`, volume discounts to `pricing_desk`, and SSO/VPC specs to `solutions_architect`. |
| **2. Inference Budget Optimization** | Classify task complexity up front; send routine requests to small/fast models and complex negotiations to frontier reasoning models. | Routing standard 10% tier discount checks to a fast Flash-tier model while escalating custom `$1M+` multi-year indemnification redlines to a higher-reasoning model. |
| **3. Load Balancing** | Distribute traffic across equivalent regional or capacity-bounded agent pools using utilization-aware selectors. | Balancing quarter-end RFP surges across regional EMEA and North America Deal Desk worker pools without saturating a single quota. |
| **4. Information Security Privilege Enforcement** | Route requests to specialists scoped with least-privilege tool and data access based on requester role or data sensitivity. | Isolating confidential margin-floor tables inside `pricing_desk` and restricted legal playbooks inside `legal_msa` so a technical pre-sales agent can never leak sensitive commercial terms. |

---

## 3. Four Router Topologies

Chapter 9 establishes four complementary Router topologies, each addressing a distinct scaling or ambiguity challenge. All four are implemented as strongly typed `Element` subclasses in `src/adp_patterns/patterns/router/`:

| Topology | Class in Repository | When to Use It | Built-In Safety Mechanism |
| :--- | :--- | :--- | :--- |
| **1. Standard Router** | `Router[InputT, OutputT]` | Flat catalog of 3-8 well-separated specialist domains. | Optional `fallback_key` or fail-fast `UnknownRouteError`. |
| **2. Multi-Layered Router** | `MultiLayeredRouter[InputT, OutputT]` | Large specialist catalogs (10-100+ domains) where a single flat selector prompt would lose accuracy. Uses the **Composite OOP pattern**: each child is either a leaf specialist or another `MultiLayeredRouter`. | Keeps every selector focused on 2-4 coarse options; records full hierarchical `route_path` (e.g., `("commercial", "pricing_desk")`). |
| **3. Ensemble Router** | `EnsembleRouter[InputT, OutputT, ReconciledT]` | Ambiguous or cross-functional requests that span multiple domains simultaneously. Combines a **Top-K Router** with a **Voter/Reconciler** (`asyncio.gather` parallel dispatch). | Deduplicates and validates candidate keys; raises `UnknownRouteError` if zero valid specialists match; synthesizes all Top-K outputs into one cohesive contract. |
| **4. Proximity Router** | `ProximityRouter[InputT, OutputT]` | Decentralized peer-to-peer networks where requests may arrive at the wrong specialist first and must be handed off to an adjacent peer without a central bottleneck. | Carries a `ProximityEnvelope` with `visited` tuple and `ttl` hop budget; enforces cycle detection (`RoutingCycleError`) and hop-limit protection (`RoutingTTLExceededError`), emitting full `hop_trace`. |

### Agent Flow Diagram: The Four Router Topologies

```mermaid
flowchart LR
    subgraph T1["1. Standard Router"]
        direction LR
        I1["InputT (RFPRequest)"] --> S1["RouteSelectorElement"]
        S1 -->|"pricing_desk"| A1["PricingDeskSpecialist"]
        S1 -->|"security_questionnaire"| A2["SecurityQuestionnaireSpecialist"]
        S1 -->|"legal_msa"| A3["LegalMSASpecialist"]
        S1 -->|"solutions_architect"| A4["SolutionsArchitectSpecialist"]
        A2 --> O1["RoutedResponse (route_path, decision, output)"]
    end

    subgraph T2["2. MultiLayeredRouter (Composite Tree)"]
        direction LR
        I2["InputT (RFPRequest)"] --> G2["GlobalDealDeskRouter (Layer 1)"]
        G2 -->|"commercial"| C2["CommercialRouter (Layer 2)"]
        G2 -->|"compliance_legal"| L2["ComplianceLegalRouter (Layer 2)"]
        C2 -->|"pricing_desk"| P2["PricingDeskSpecialist"]
        C2 -->|"solutions_architect"| SA2["SolutionsArchitectSpecialist"]
        L2 -->|"security_questionnaire"| SEC2["SecurityQuestionnaireSpecialist"]
        L2 -->|"legal_msa"| LEG2["LegalMSASpecialist"]
        P2 --> O2["RoutedResponse (route_path: commercial -> pricing_desk)"]
    end

    subgraph T3["3. EnsembleRouter (Top-K Parallel + Reconciler)"]
        direction LR
        I3["InputT (Hybrid RFP)"] --> RS3["RankedRouteSelectorElement"]
        RS3 -->|"Top-1 (asyncio.gather)"| E1["PricingDeskSpecialist"]
        RS3 -->|"Top-2 (asyncio.gather)"| E2["LegalMSASpecialist"]
        E1 --> REC3["EnsembleRFPReconciler"]
        E2 --> REC3
        REC3 --> O3["EnsembleRouteResult (ReconciledRFPResponse)"]
    end

    subgraph T4["4. ProximityRouter (Decentralized Handoff + Cycle/TTL Guard)"]
        direction LR
        I4["ProximityEnvelope (visited=(), ttl=3)"] --> N1["Node: solutions_architect"]
        N1 -->|"defer (ttl=2, cycle check)"| N2["Node: legal_msa"]
        N2 -->|"handle locally"| O4["ProximityRouteResult (hop_trace: solutions_architect -> legal_msa)"]
    end
```

---

## 4. Router vs. Guardrail vs. Orchestrator vs. Swarm

Because several agent patterns inspect inputs and control execution flow, choosing the right pattern depends on whether you are **filtering**, **dispatching**, **planning**, or **collaborating**:

| Dimension | **Guardrail** (Chapter 4) | **Router** (Chapter 9) | **Orchestrator** (Planner-Executor) | **Swarm** (Multi-Agent Mesh) |
| :--- | :--- | :--- | :--- | :--- |
| **Core Responsibility** | Binary or policy-based allow/block gate at a boundary. | Classify an input and dispatch it to the best specialist(s) without mutating the payload. | Dynamically decompose a complex goal into multi-step dependent plans and coordinate state across steps. | Open-ended peer-to-peer conversation and iterative handoffs among autonomous agents. |
| **Routing Topology** | Linear pass-through or halt. | 1-to-1 (`Router`, `MultiLayeredRouter`), 1-to-K parallel (`EnsembleRouter`), or bounded peer hop (`ProximityRouter`). | Central stateful DAG / loop over dynamic subtasks. | Unstructured or loosely bounded peer graph. |
| **Input / Output Mutation** | Inspects and blocks or redacts; does not pick among domain specialists. | Strict **input forwarding** and **output forwarding** (except `EnsembleRouter` reconciliation). | Rewrites intermediate prompts, manages shared working memory, and merges multi-step state. | Agents append to shared conversation history and negotiate next steps. |
| **Predictability & Latency** | Very high predictability; 1 check overhead. | High predictability; 1 lightweight classification hop (`O(log N)` for hierarchical trees). | Moderate predictability; variable step count and latency. | Lowest predictability; vulnerable to loops without explicit TTL/cycle guards like `ProximityRouter`. |

---

## 5. Architectural Tradeoffs

### What You Gain

- **Elimination of Prompt & Tool Bloat**: Each specialist receives only the instructions, schemas, and tools relevant to its domain, boosting accuracy and cutting per-specialist input tokens.
- **Least-Privilege Security Isolation**: Sensitive commercial pricing rules, legal playbooks, and technical architecture tools remain strictly isolated behind their respective specialist boundaries.
- **Clean Scalability via Composite Trees**: When a flat router grows beyond ~8 routes, swapping in `MultiLayeredRouter` keeps every selector prompt small and high-accuracy without changing the caller's contract.
- **Resilience to Ambiguity & Misrouting**: `EnsembleRouter` hedges ambiguous cross-functional inputs via concurrent Top-K execution, while `ProximityRouter` recovers gracefully from misrouted entry points with deterministic cycle (`RoutingCycleError`) and hop-limit (`RoutingTTLExceededError`) guarantees.

### What It Costs (and How to Mitigate It)

- **Misclassification Blast Radius**: In a standard 1-to-1 `Router`, a single selector error sends the request to the wrong specialist.
  - *Mitigation*: Use structured `RouteDecision` with explicit confidence thresholds, provide a safe `fallback_key`, use `EnsembleRouter` (`top_k=2`) for cross-functional inputs, or deploy `ProximityRouter` so a specialist can hand off a misrouted request to a peer.
- **Extra Classification Hop Latency**: Every routing layer adds one selector call before the specialist executes.
  - *Mitigation*: Run selectors on fast, low-latency Flash-tier models (`gemini-2.5-flash`) with `temperature=0.0` and minimal output schemas (`RouteDecision`), or use deterministic rule-based `Element` selectors for obvious metadata matches.
- **Hop-Loop & Infinite-Deferral Risk in Peer Networks**: In decentralized `ProximityRouter` graphs, two specialists can ping-pong a borderline request forever.
  - *Mitigation*: Enforce immutable `visited` tracking (`RoutingCycleError`) and a strictly decrementing `ttl` hop budget (`RoutingTTLExceededError`) inside `ProximityEnvelope`.

---

## 6. Real-World Scenario: Enterprise SaaS RevOps / Deal Desk — Inbound RFP & Procurement Request Dispatcher

To demonstrate all four Chapter 9 Router topologies in a single cohesive system, we build **`DealDeskDispatcher`**, an asynchronous Enterprise SaaS RevOps / Deal Desk routing engine handling four realistic B2B procurement scenarios:

1. **Scenario 1 — Direct Domain Triage (`Router`)**:
   - *Request (`RFP-2026-101`, Northwind FinTech, `$320K ARR`)*: Enterprise InfoSec team requests SOC 2 Type II report, EU Frankfurt data residency attestation, and KMS customer-managed encryption key specifications.
   - *Flow*: `Router` classifies directly to `security_questionnaire` (`route_path=("security_questionnaire",)`).
2. **Scenario 2 — Hierarchical Coarse-to-Fine Triage (`MultiLayeredRouter`)**:
   - *Request (`RFP-2026-102`, Globex Manufacturing, `$680K ARR`)*: VP of Procurement requests a 3-year enterprise seat ramp (`500 -> 1,500 -> 3,000` seats) with a 22% multi-year volume discount and price-cap renewal protection.
   - *Flow*: `GlobalDealDeskRouter` (Layer 1) routes to `commercial`, then `CommercialRouter` (Layer 2) routes to `pricing_desk`, recording `route_path=("commercial", "pricing_desk")`.
3. **Scenario 3 — Ambiguous Cross-Functional RFP Hedge (`EnsembleRouter`, Top-2 Parallel + Synthesis)**:
   - *Request (`RFP-2026-103`, Apex Global Logistics, `$1.2M ARR`)*: Hybrid executive procurement ask combining a 28% volume discount on 4,000 enterprise seats *and* custom MSA redlines raising the vendor liability cap to 3x annual fees with bespoke GDPR DPA clauses.
   - *Flow*: `RankedRouteSelectorElement` ranks `["pricing_desk", "legal_msa", "solutions_architect"]`; `EnsembleRouter(top_k=2)` dispatches to `pricing_desk` and `legal_msa` **concurrently via `asyncio.gather`**, and `EnsembleRFPReconciler` synthesizes both specialist outputs into a single `ReconciledRFPResponse` requiring joint commercial-legal signoff.
4. **Scenario 4 — Misrouted Peer Handoff with Cycle & TTL Guard (`ProximityRouter`)**:
   - *Request (`RFP-2026-104`, Meridian Health Systems, `$540K ARR`)*: Initially lands on `solutions_architect` because the subject mentions "99.99% API uptime SLA", but the body demands uncapped consequential damages and custom MSA indemnification language for SLA breaches.
   - *Flow*: `solutions_architect` node inspects the payload, defers to its registered peer `legal_msa` (`ttl` decrements `3 -> 2`, `visited` updates `("solutions_architect",)` -> `("solutions_architect", "legal_msa")`), and `legal_msa` handles the redline locally, emitting `ProximityRouteResult` with full `hop_trace`.

### End-to-End Architecture (`DealDeskDispatcher`)

```mermaid
flowchart TD
    Disp["DealDeskDispatcher (Concurrent asyncio.gather Across 4 Router Topologies)"]

    Disp --> S1["Scenario 1: Direct Domain Triage (Router)"]
    Disp --> S2["Scenario 2: Hierarchical Triage (MultiLayeredRouter)"]
    Disp --> S3["Scenario 3: Cross-Functional Hedge (EnsembleRouter Top-2)"]
    Disp --> S4["Scenario 4: Misrouted Peer Handoff (ProximityRouter)"]

    subgraph P1["Flat Specialist Registry"]
        S1 --> Sel1["RouteSelectorElement (4 Routes)"]
        Sel1 -->|"security_questionnaire"| Sec1["SecurityQuestionnaireSpecialist"]
        Sec1 --> Out1["RoutedResponse (route_path: security_questionnaire)"]
    end

    subgraph P2["Composite Coarse-to-Fine Tree"]
        S2 --> L1["GlobalDealDeskRouter (commercial | compliance_legal)"]
        L1 -->|"commercial"| L2["CommercialRouter (pricing_desk | solutions_architect)"]
        L2 -->|"pricing_desk"| Price2["PricingDeskSpecialist"]
        Price2 --> Out2["RoutedResponse (route_path: commercial -> pricing_desk)"]
    end

    subgraph P3["Top-K Parallel Dispatch + Reconciliation"]
        S3 --> Rank3["RankedRouteSelectorElement"]
        Rank3 -->|"Top-1"| Price3["PricingDeskSpecialist"]
        Rank3 -->|"Top-2"| Legal3["LegalMSASpecialist"]
        Price3 --> Rec3["EnsembleRFPReconciler"]
        Legal3 --> Rec3
        Rec3 --> Out3["EnsembleRouteResult (ReconciledRFPResponse)"]
    end

    subgraph P4["Decentralized Peer Mesh (Cycle + TTL Protected)"]
        S4 --> Env4["ProximityEnvelope (ttl=3, visited=())"]
        Env4 --> NodeSA["ProximityRouter: solutions_architect"]
        NodeSA -->|"defer (ttl=2)"| NodeLegal["ProximityRouter: legal_msa"]
        NodeLegal -->|"handle locally"| Out4["ProximityRouteResult (hop_trace: solutions_architect -> legal_msa)"]
    end

    Out1 --> Report["DealDeskDispatchReport"]
    Out2 --> Report
    Out3 --> Report
    Out4 --> Report
```

### Module-by-Module Deep Dive

Every class resides in its own dedicated `snake_case` module under `src/adp_patterns/patterns/router/`:

- **Core Router Primitives & Errors**:
  - `unknown_route_error.py` (`UnknownRouteError(ADPError)`): Raised when a selector returns an unmapped route key with no `fallback_key` configured, or when `EnsembleRouter` finds zero valid specialist keys.
  - `routing_cycle_error.py` (`RoutingCycleError(ADPError)`): Raised by `ProximityRouter` when a peer deferral targets a node already recorded in `envelope.visited`.
  - `routing_ttl_exceeded_error.py` (`RoutingTTLExceededError(ADPError)`): Raised by `ProximityRouter` when a peer deferral is requested with `envelope.ttl <= 0`.
  - `router.py` (`Router[InputT, OutputT]`): Canonical single-layer classification and dispatch with optional `fallback_key`, input/output forwarding, and `RoutedResponse[OutputT]` audit trace.
  - `multi_layered_router.py` (`MultiLayeredRouter[InputT, OutputT]`): Composite hierarchical router supporting arbitrary nesting of routers and leaf specialists while recording the full `route_path`.
  - `ensemble_router.py` (`EnsembleRouter[InputT, OutputT, ReconciledT]`): Top-K parallel router (`asyncio.gather`) coupled with a typed `reconciler` element.
  - `proximity_router.py` (`ProximityRouter[InputT, OutputT]`): Decentralized peer-handoff node with mutual `add_neighbor(...)` linking, `visited` cycle guard, and `ttl` hop budget enforcement.
- **Enterprise SaaS Deal Desk Selectors, Specialists & Reconciler**:
  - `route_selector_element.py` (`RouteSelectorElement`): Reusable `IntelligentElement[RFPRequest, RouteDecision]` parameterized by an explicit route catalog (`allowed_routes`) and `task_tag`.
  - `ranked_route_selector_element.py` (`RankedRouteSelectorElement`): `IntelligentElement[RFPRequest, RankedRouteDecision]` ranking candidate specialists for cross-functional RFPs (`task_tag="router_ensemble_ranker"`).
  - `pricing_desk_specialist.py` (`PricingDeskSpecialist`): Handles multi-year ramps, volume discounts, and ARR margin floors (`task_tag="router_specialist_pricing"`).
  - `security_questionnaire_specialist.py` (`SecurityQuestionnaireSpecialist`): Handles SOC 2 Type II, ISO 27001, data residency, and KMS encryption reviews (`task_tag="router_specialist_security"`).
  - `legal_msa_specialist.py` (`LegalMSASpecialist`): Handles MSA redlines, liability caps, indemnification, and GDPR DPA clauses (`task_tag="router_specialist_legal"`).
  - `solutions_architect_specialist.py` (`SolutionsArchitectSpecialist`): Handles SSO/SAML, VPC peering, API throughput SLAs, and integration blueprints (`task_tag="router_specialist_sa"`).
  - `ensemble_rfp_reconciler.py` (`EnsembleRFPReconciler`): Synthesizes parallel `SpecialistDispatchResult[SpecialistResponse]` outputs into a unified `ReconciledRFPResponse` (`task_tag="router_ensemble_reconciler"`).
- **End-to-End Orchestrator, Fixtures & Data Models**:
  - `deal_desk_dispatcher.py` (`DealDeskDispatcher`): Composes all four Router topologies and executes them concurrently via `asyncio.gather`, emitting `DealDeskDispatchReport`.
  - `rfp_fixtures.py` (`build_sample_deal_desk_requests`) and `mock_rules.py` (`build_router_mock_rules`): Four realistic Enterprise SaaS RFP scenarios and deterministic offline mock rules.
  - `models/`: `DealDeskDomain`, `RFPRequest`, `RouteDecision`, `RankedRouteDecision`, `RoutedResponse`, `SpecialistDispatchResult`, `EnsembleRouteResult`, `ProximityEnvelope`, `ProximityRouteResult`, `SpecialistResponse`, `ReconciledRFPResponse`, and `DealDeskDispatchReport`.

---

## 7. How to Run

The repository runs out-of-the-box with **zero API key required** via deterministic Mock/Demo mode (`MockLLMClient`), and switches seamlessly to live Google Gemini (`gemini-2.5-flash`) when `GEMINI_API_KEY` is configured.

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
python examples/run_router_deal_desk.py

# Or explicitly force mock mode even if GEMINI_API_KEY is set
python examples/run_router_deal_desk.py --mock
```

### Option B: Live Google Gemini Mode

```bash
export GEMINI_API_KEY="your-gemini-api-key"
python examples/run_router_deal_desk.py
```

### Running the Test Suite

```bash
pytest tests/patterns/router/
```

All tests execute deterministically without external services or API keys and verify:
- Standard `Router` direct dispatch, input/output forwarding, `fallback_key` activation (`used_fallback=True`), and `UnknownRouteError` on invalid keys
- `MultiLayeredRouter` recursive Composite traversal across 2+ layers, full `route_path` accumulation (e.g., `("commercial", "pricing_desk")`), and leaf/nested fallback behavior
- `EnsembleRouter` Top-K parallel execution via `asyncio.gather`, candidate deduplication/filtering, `UnknownRouteError` when zero valid candidates match, and `ReconciledRFPResponse` synthesis
- `ProximityRouter` local handling, single- and multi-hop peer deferral with `hop_trace` and `ttl` decrement, cycle detection raising `RoutingCycleError`, and hop-budget exhaustion raising `RoutingTTLExceededError`
- End-to-end `DealDeskDispatcher` execution across all four Enterprise SaaS Deal Desk scenarios producing a validated `DealDeskDispatchReport`
