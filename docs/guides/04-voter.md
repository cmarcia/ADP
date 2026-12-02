# Pattern 04: The Voter Pattern — Leveraging Stochasticity for Improved Outputs

*Based on Chapter 6 of Agent Design Patterns (Peter Belcak, Manning MEAP v2) — demonstrated with an original Cybersecurity / SOC Operations scenario.*

---

## 1. The Problem: Stochastic Variance in High-Stakes Decisions

When an AI agent classifies a high-stakes operational event—such as deciding whether a suspicious cloud security alert warrants immediately isolating a production database host—a single LLM inference call is a fragile point of failure.

Consider a Security Operations Center (SOC) automating initial alert triage across thousands of daily telemetry events:

1. **Single-Shot Variance Under Ambiguity**: Given the exact same telemetry payload, one sampling trajectory may classify an anomalous IAM token replay as `CRITICAL` and recommend `ISOLATE_HOST`, while another trajectory rationalizes it as a routine CI/CD deployment and classifies it as `LOW`. Neither call reveals how uncertain the model actually was.
2. **Self-Reported Confidence Is Poorly Calibrated**: Asking a single LLM to output a `"confidence": 0.95` field is notoriously unreliable—models routinely assign high verbal confidence to hallucinated or brittle reasoning paths.
3. **Single-Persona Blind Spots**: A generalist triage prompt often over-indexes on one signal (for example, noisy firewall logs) while overlooking subtle identity privilege escalation or container runtime anomalies.
4. **Silent Over-Reduction in Complex Incidents**: Even when multiple specialists analyze an alert, naive majority voting can silently discard a rare but legally mandatory finding—such as a single compliance analyst flagging a 72-hour GDPR breach notification window that security engineers did not mention.

The **Voter** pattern turns stochasticity from a liability into a measurable reliability signal: **run multiple independent inference trajectories in parallel, then combine their outputs with a deterministic, unintelligent reconciliation procedure that exposes both the consensus decision and the exact degree of disagreement**.

---

## 2. How the Voter Pattern Works

A **Voter** fans an input out to $N$ independent parallel executions via `asyncio.gather`, collects all $N$ structured votes, and passes them to a deterministic reconciliation function. Because reconciliation is pure code—never another opaque LLM call—the caller receives both the winning decision and mathematically auditable uncertainty metrics.

### Three Key Architectural Characteristics

| Characteristic | What It Means | Engineering Benefit |
| :--- | :--- | :--- |
| **1. Explicit Diversity** | Votes are generated from genuinely distinct trajectories—via non-zero sampling temperature, input perturbation (`perturbation(input_data, vote_index)`), distinct specialist personas (`CommitteeVoter`), or distinct analytical objectives (`DivergentCommitteeVoter`). | Prevents identical copies of the same deterministic failure mode and surfaces genuine uncertainty across reasoning paths. |
| **2. Parallel Independence** | All $N$ invocations execute concurrently via `asyncio.gather` with zero shared mutable state and zero visibility into peer votes. | Keeps wall-clock latency close to a single inference call (`O(1)` latency relative to `N`) and eliminates anchoring or groupthink bias. |
| **3. Unintelligent Reconciliation** | Votes are combined by deterministic code (majority tally, median/mean/spread statistics, or deduplicated union) rather than an LLM synthesizer. | Guarantees reproducibility, zero hallucinated reconciliation, and quantitative confidence signals (agreement ratio, Shannon entropy, score spread). |

### Quantifying Uncertainty: Agreement Ratio & Shannon Entropy

A majority vote alone hides the difference between a landslide and a coin flip. A 3-to-2 decision and a 5-to-0 decision both produce the same winning label, yet they demand completely different operational responses in a SOC.

To measure vote dispersion rigorously, `reconcile_majority_votes` computes the empirical vote distribution $p_i = \frac{c_i}{N}$ across observed labels and calculates **Shannon distribution entropy** in bits:

$$H = -\sum_{i} p_i \log_2(p_i)$$

Because raw entropy grows with the number of distinct options, we also compute **normalized entropy** relative to the maximum possible dispersion for $N$ votes ($\log_2 N$ when $N > 1$, or `0.0` when $N = 1$):

$$H_{\text{norm}} = \frac{H}{\log_2(N)} \in [0.0, 1.0]$$

- **$H_{\text{norm}} = 0.0$**: Perfect unanimity—every vote selected the exact same label.
- **$H_{\text{norm}} \to 1.0$**: Maximum disagreement—votes scattered evenly across distinct labels.

#### Worked Numerical Example ($N = 5$ SOC Analyst Votes)

| Scenario | Vote Tally ($N = 5$) | Distribution ($p_i$) | Agreement Ratio | Shannon Entropy $H$ (bits) | Normalized Entropy $H / \log_2(5)$ | Operational Routing (`threshold = 0.65`) |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| **Unanimous Critical** | 5 `CRITICAL` | `1.0` | `1.00` (5/5) | `0.0000` | `0.0000` | Auto-Containment Approved |
| **Strong Majority** | 4 `CRITICAL`, 1 `HIGH` | `0.8, 0.2` | `0.80` (4/5) | `0.7219` | `0.3109` | Auto-Containment Approved |
| **Split Vote (Ambiguous)** | 2 `HIGH`, 1 `CRITICAL`, 1 `MEDIUM`, 1 `LOW` | `0.4, 0.2, 0.2, 0.2` | `0.40` (2/5) | `1.9219` | `0.8277` | **Escalate to Human SOC Lead** |

In the split-vote row, `HIGH` technically wins the plurality with 2 votes—yet `normalized_entropy = 0.8277` immediately alerts the orchestration layer that the analysts have no meaningful consensus, triggering human escalation instead of blind automation.

### Voter vs. Resampler vs. Decompose-Process-Recombine (DPR)

These three patterns all invoke multiple LLM calls per user request, but they solve fundamentally different problems:

| Dimension | Voter (Chapter 6) | Resampler (Chapter 5) | DPR (Chapter 8) |
| :--- | :--- | :--- | :--- |
| **Execution Topology** | **Parallel fan-out** (`asyncio.gather`) of $N$ independent calls. | **Sequential loop** up to `n_max_trials`, stopping on first pass. | **Parallel fan-out** across distinct *sub-problems* split from the input. |
| **Input to Each Worker** | **Same whole problem** (or light perturbation / different persona). | **Same whole problem** (discarded on failure, zero feedback). | **Disjoint partitions** of the original problem. |
| **How Outputs Are Combined** | **Deterministic reconciliation** (majority, median/spread, or union). | **Selection of first valid candidate** verified by an assessor. | **Recombination** (often intelligent synthesis) of partial solutions into a whole. |
| **Primary Goal** | Reduce variance, detect uncertainty, and eliminate single-model/persona bias. | Guarantee a hard pass/fail constraint is met at a code-AI interface. | Conquer context limits and multi-part task complexity. |

### Agent Flow Diagram: Voter, Committee, and Divergent Committee

```mermaid
flowchart LR
    subgraph MV["1. Voter (Single Worker, N Parallel Votes)"]
        direction LR
        MIn["SecurityAlert"] --> MPert["Optional Perturbation (0..N-1)"]
        MPert --> MW1["TriageAnalystElement (Vote 1)"]
        MPert --> MW2["TriageAnalystElement (Vote 2)"]
        MPert --> MWN["TriageAnalystElement (Vote N)"]
        MW1 --> MRec["Deterministic Majority + Shannon Entropy"]
        MW2 --> MRec
        MWN --> MRec
        MRec --> MOut["MajorityVoteResult"]
    end

    subgraph CV["2. CommitteeVoter (Distinct Judges, Shared Objective)"]
        direction LR
        CIn["SecurityAlert"] --> CJ1["NetworkForensicsJudge (0-100 Score)"]
        CIn --> CJ2["IdentityAccessJudge (0-100 Score)"]
        CIn --> CJ3["CloudRuntimeJudge (0-100 Score)"]
        CJ1 --> CRec["Deterministic Mean / Median / Spread"]
        CJ2 --> CRec
        CJ3 --> CRec
        CRec --> COut["CommitteeScoreResult"]
    end

    subgraph DV["3. DivergentCommitteeVoter (Loose Ensemble, Divergent Objectives)"]
        direction LR
        DIn["SecurityAlert"] --> DS1["AttackVectorHunter (MITRE + Persistence)"]
        DIn --> DS2["BlastRadiusAssessor (Impact + Collateral)"]
        DIn --> DS3["ComplianceNotifier (GDPR / Legal Hold)"]
        DS1 --> DRec["Non-Reductive Union + Deduplication"]
        DS2 --> DRec
        DS3 --> DRec
        DRec --> DOut["DivergentFindingsReport"]
    end
```

---

## 3. Architectural Tradeoffs

### What You Gain

- **Calibrated Uncertainty Detection**: Entropy (`normalized_entropy`) and committee score spread (`score_spread`, `std_dev`) give downstream code a rigorous, model-agnostic escalation trigger without trusting self-reported LLM confidence scores.
- **Flat Wall-Clock Latency**: Because all $N$ votes run concurrently via `asyncio.gather`, a 5-vote panel finishes in roughly the p95 latency of a single LLM call rather than $5\times$ sequential latency.
- **Full Auditability & Interpretability**: Every individual vote, numeric score, and specialist rationale is preserved in the typed output model, enabling post-incident audits and threshold tuning.
- **Bias Mitigation Across Perspectives**: `CommitteeVoter` and `DivergentCommitteeVoter` force evaluation across distinct analytical lenses (network, identity, cloud runtime, compliance) so no single rubric dominates silently.

### What It Costs (and How to Mitigate It)

- **$N\times$ Compute & Token Multiplier**: Running 5 parallel analyst votes consumes $5\times$ the prompt and completion tokens of a single call.
  - *Mitigation*: Reserve Voter for high-leverage decision points (severity classification, containment approval, compliance gating), use fast Flash-tier models (`gemini-2.5-flash`), and keep vote schemas compact.
- **Correlated Blind Spots in Single-Worker Voting**: If the base model systematically misinterprets a specific log format, running the same prompt 5 times can produce a confident, zero-entropy *wrong* consensus.
  - *Mitigation*: Pair `Voter` with input perturbations (reordering evidence sections or framing), use `CommitteeVoter` with distinct domain rubrics (or heterogeneous model providers), and backstop critical paths with deterministic rules.
- **Threshold Calibration Overhead**: Setting `escalate_entropy_threshold` too low floods human analysts; setting it too high lets ambiguous decisions slip through.
  - *Mitigation*: Log `shannon_entropy_bits`, `normalized_entropy`, and `score_spread` on historical labeled incidents to calibrate escalation cutoffs empirically.

---

## 4. Voter Variants Compared

Chapter 6 distinguishes three closely related parallel-reconciliation structures, all implemented as first-class generic `Element` classes in `src/adp_patterns/patterns/voter/`:

| Variant | Class in Repository | Parallel Workers | Reconciliation Strategy | Best Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **Standard Voter** | `Voter[InputT, VoteT, ResultT]` | Single `worker: Element[InputT, VoteT]` invoked `n_votes` times in parallel (with optional `perturbation(input_data, vote_index)`). | **Reductive**: Majority vote, vote probability distribution, agreement ratio, and Shannon entropy. | Stabilizing stochastic classification/routing decisions and detecting high-uncertainty split votes. |
| **Committee** | `CommitteeVoter[InputT, VoteT, ResultT]` | Fixed sequence of **distinct specialist IEs** sharing the same scoring or classification objective. | **Reductive (Statistical)**: Mean, median, min/max, population standard deviation, and score spread. | Reducing single-persona or single-model bias when scoring risk, quality, or severity on a shared scale. |
| **Divergent Committee ("Loose Ensemble")** | `DivergentCommitteeVoter[InputT, FindingT, ResultT]` | Fixed sequence of specialist IEs with **deliberately divergent objectives**. | **Non-Reductive (Aggregative)**: Union, case-insensitive deduplication, and preservation of every domain's critical flags. | Comprehensive incident analysis where a critical finding unique to one domain (e.g., regulatory breach notice) must never be outvoted. |

---

## 5. Real-World Scenario: SOC Multi-Analyst Threat Alert Triage & Containment Consensus

To demonstrate all three Voter variants working together in production, we build **`SOCAlertTriageEngine`**, an asynchronous security operations triage system that evaluates incoming `SecurityAlert` telemetry across three parallel voting stages before deciding whether automated containment can proceed or a human SOC lead must intervene.

### End-to-End Architecture (`SOCAlertTriageEngine`)

```mermaid
flowchart TD
    Alert["SecurityAlert (Network, Identity, Cloud Runtime Telemetry)"] --> S1
    Alert --> S2
    Alert --> S3

    subgraph S1["Stage 1: Voter (5x Parallel TriageAnalystElement)"]
        V1["5 Independent Severity + Containment Votes"] --> VRec["reconcile_majority_votes (Majority + Shannon Entropy)"]
    end

    subgraph S2["Stage 2: CommitteeVoter (3 Specialist Risk Judges)"]
        C1["NetworkForensicsJudge"] --> CRec["reconcile_committee_scores (Mean, Median, Std Dev, Spread)"]
        C2["IdentityAccessJudge"] --> CRec
        C3["CloudRuntimeJudge"] --> CRec
    end

    subgraph S3["Stage 3: DivergentCommitteeVoter (3 Loose-Ensemble Specialists)"]
        D1["AttackVectorHunter"] --> DRec["aggregate_divergent_findings (Non-Reductive Union + Dedup)"]
        D2["BlastRadiusAssessor"] --> DRec
        D3["ComplianceNotifier"] --> DRec
    end

    VRec --> Gate{"Entropy >= 0.65 OR Spread >= 20?"}
    CRec --> Gate
    DRec --> Report["SOCTriageReport (Full Audit Trail)"]
    Gate -- "No (High Consensus)" --> Auto["Auto-Containment Approved (escalated_to_human_lead=False)"]
    Gate -- "Yes (High Uncertainty / Disagreement)" --> Esc["Escalate to Human SOC Lead (escalated_to_human_lead=True)"]
    Auto --> Report
    Esc --> Report
```

### Module-by-Module Deep Dive

Every class resides in its own dedicated `snake_case` module under `src/adp_patterns/patterns/voter/`:

- **Core Voter Abstractions**:
  - `voter.py` (`Voter[InputT, VoteT, ResultT]`): Generic parallel majority-voting `Element` dispatching `n_votes` independent runs of `worker` via `asyncio.gather`, with optional `perturbation(input_data, vote_index)` and deterministic `reconcile` callback.
  - `committee_voter.py` (`CommitteeVoter[InputT, VoteT, ResultT]`): Generic parallel committee `Element` dispatching the same input to a sequence of distinct judge elements sharing a common objective, followed by deterministic reconciliation.
  - `divergent_committee_voter.py` (`DivergentCommitteeVoter[InputT, FindingT, ResultT]`): Generic loose-ensemble `Element` dispatching the same input to specialists with divergent objectives and combining outputs via a non-reductive `aggregate` callback.
  - `reconciliation.py`: Pure deterministic reconciliation functions (`compute_shannon_entropy`, `reconcile_majority_votes`, `reconcile_committee_scores`, `aggregate_divergent_findings`) with zero LLM calls and zero hidden state.
- **Cybersecurity / SOC Operations Elements**:
  - `triage_analyst_element.py` (`TriageAnalystElement`): Stochastic `IntelligentElement[SecurityAlert, AlertVote]` (`task_tag="soc_alert_triage"`, `temperature=0.7`) used as the repeated worker in Stage 1 `Voter`.
  - `network_forensics_judge.py` (`NetworkForensicsJudge`), `identity_access_judge.py` (`IdentityAccessJudge`), `cloud_runtime_judge.py` (`CloudRuntimeJudge`): Three specialist committee judges (`IntelligentElement[SecurityAlert, RiskScoreVote]`) scoring 0-100 risk from distinct telemetry planes.
  - `attack_vector_hunter.py` (`AttackVectorHunter`), `blast_radius_assessor.py` (`BlastRadiusAssessor`), `compliance_notifier.py` (`ComplianceNotifier`): Three divergent specialists (`IntelligentElement[SecurityAlert, SpecialistFinding]`) producing non-overlapping MITRE ATT&CK, production blast-radius, and regulatory notification findings.
  - `soc_alert_triage_engine.py` (`SOCAlertTriageEngine`): End-to-end orchestrator running all three Voter stages concurrently and evaluating deterministic escalation gates to emit `SOCTriageReport`.
- **Structured Data Models (`patterns/voter/models/`)**:
  - `alert_severity.py` (`AlertSeverity`), `containment_action.py` (`ContainmentAction`), `security_alert.py` (`SecurityAlert`), `alert_vote.py` (`AlertVote`), `majority_vote_result.py` (`MajorityVoteResult[VoteT]`), `risk_score_vote.py` (`RiskScoreVote`), `committee_score_result.py` (`CommitteeScoreResult`), `specialist_finding.py` (`SpecialistFinding`), `divergent_findings_report.py` (`DivergentFindingsReport`), and `soc_triage_report.py` (`SOCTriageReport`).

### Two End-to-End Scenarios Demonstrated

1. **Scenario 1 — High-Consensus Critical Alert (`ALERT-2026-0891`: Production Database Exfiltration & Rootkit Drop)**:
   - **Stage 1 (`Voter`, 5 parallel votes)**: 4 votes `CRITICAL` / `ISOLATE_HOST`, 1 vote `HIGH` / `ISOLATE_HOST` -> `agreement_ratio=0.80`, `shannon_entropy_bits=0.7219`, `normalized_entropy=0.3109` (`< 0.65`, no escalation).
   - **Stage 2 (`CommitteeVoter`, 3 judges)**: Network (`94`), Identity (`89`), Cloud Runtime (`92`) -> `mean=91.67`, `median=92.0`, `score_spread=5` (`< 20`, tight consensus).
   - **Stage 3 (`DivergentCommitteeVoter`, 3 specialists)**: Preserves all unique findings—C2 reverse shell persistence (`AttackVectorHunter`), billing cluster exposure (`BlastRadiusAssessor`), and 72-hour GDPR notification clock (`ComplianceNotifier`)—with zero findings outvoted.
   - **Outcome**: `escalated_to_human_lead=False` (Auto-Containment Approved).
2. **Scenario 2 — Ambiguous High-Entropy Split-Vote Alert (`ALERT-2026-0904`: Unusual Off-Hours Service-Account API Burst)**:
   - **Stage 1 (`Voter`, 5 parallel votes)**: Split across 2 `HIGH`, 1 `CRITICAL`, 1 `MEDIUM`, 1 `LOW` -> `agreement_ratio=0.40`, `shannon_entropy_bits=1.9219`, `normalized_entropy=0.8277` (`>= 0.65`, triggers escalation).
   - **Stage 2 (`CommitteeVoter`, 3 judges)**: Network (`38`), Identity (`84`), Cloud Runtime (`61`) -> `mean=61.0`, `median=61.0`, `score_spread=46` (`>= 20`, high inter-judge disagreement).
   - **Stage 3 (`DivergentCommitteeVoter`, 3 specialists)**: Captures token-replay hypothesis, low immediate runtime blast radius, and audit-log retention requirements so the human SOC lead receives a complete briefing.
   - **Outcome**: `escalated_to_human_lead=True` with explicit `escalation_reasons` citing both high vote entropy and wide committee score spread.

---

## 6. How to Run

The repository runs out-of-the-box with **zero API key required** via deterministic Mock/Demo mode (powered by `MockRule.responses` sequential playback in `MockLLMClient`), and switches seamlessly to live Google Gemini (`gemini-2.5-flash` via `google-genai`) when `GEMINI_API_KEY` is configured.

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
python examples/run_voter_soc_triage.py

# Or explicitly force mock mode even if GEMINI_API_KEY is set
python examples/run_voter_soc_triage.py --mock
```

### Option B: Live Google Gemini Mode

```bash
export GEMINI_API_KEY="your-gemini-api-key"
python examples/run_voter_soc_triage.py
```

### Running the Test Suite

```bash
pytest tests/patterns/voter/
```

All tests execute deterministically against `MockLLMClient` and verify:
- True parallel fan-out (`asyncio.gather`) and optional input perturbation indexing in `Voter`
- Exact Shannon entropy (`H` in bits), normalized entropy (`H / log2(n_votes)`), agreement ratio, and deterministic tie-breaking in `reconcile_majority_votes`
- Statistical reconciliation (mean, median, min/max, population standard deviation, score spread, and disagreement flagging) in `CommitteeVoter`
- Non-reductive union, case-insensitive action deduplication, and preservation of unique critical flags in `DivergentCommitteeVoter`
- End-to-end `SOCAlertTriageEngine` routing for both high-consensus auto-containment and high-entropy human-lead escalation
