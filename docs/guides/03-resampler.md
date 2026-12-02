# Pattern 03: The Resampler Pattern — Reliability Through Repeated Sampling

*Based on Chapter 5 of Agent Design Patterns (Peter Belcak, Manning MEAP v2) — demonstrated with an original Food & Nutrition Tech scenario.*

---

## 1. The Problem: Stochasticity at Code-AI Interfaces

Modern language models are inherently stochastic. Even with a crisp system instruction and a strict Pydantic JSON schema, a single inference call does not guarantee that every semantic or numerical invariant holds. When an AI element sits behind a **code-AI interface**—where deterministic downstream software expects hard constraints to be satisfied—that residual failure rate becomes an immediate production hazard.

Consider an automated nutrition platform generating personalized daily meal plans for users with severe food allergies and strict clinical macro targets (calorie window, minimum protein, maximum net carbs):

1. **Single-Shot Constraint Drift**: A generator prompted to "avoid peanuts and stay under 45g net carbs" might satisfy all constraints 75% of the time—yet on the remaining 25% of requests it slips in peanut sauce or totals 62g net carbs. In food and nutrition tech, a single missed allergen is unacceptable.
2. **Naive Retry Loops Hide Costs and Unbounded Latency**: Ad-hoc `while True:` loops around LLM calls risk infinite retries, runaway token spend, and silent degradation when a user's constraints are genuinely impossible to satisfy.
3. **Over-Engineering With Multi-Turn Self-Critique**: Teams often jump straight to feeding every error message back into a multi-turn conversational loop. That inflates prompt context on every turn, increases token cost super-linearly, and can unintentionally teach the generator to game the verifier rather than produce genuinely sound outputs.
4. **Under-Utilizing Stochasticity for Exploration**: Conversely, when a team locks `temperature=0.0` to eliminate variance, the model collapses onto repetitive, uninspired outputs—proposing the exact same grilled chicken salad every day instead of discovering novel combinations from the user's pantry.

The **Resampler** pattern addresses both sides of stochasticity with one simple, disciplined control structure: **bounded, stateless repeated sampling paired with an independent criterion assessor**.

---

## 2. How the Resampler Pattern Works

A **Resampler** wraps a stochastic worker `Element` and an independent `assessor` `Element` inside a bounded sequential trial loop (`n_max_trials`). On each trial, the worker generates a fresh candidate from the original input, and the assessor emits a binary `CriterionAssessment` (`passed: bool`). The loop halts immediately on the first passing candidate—or raises a typed `ResamplingFailureError` carrying full trial telemetry if `n_max_trials` is exhausted.

### Three Key Architectural Characteristics

| Characteristic | What It Means | Engineering Benefit |
| :--- | :--- | :--- |
| **1. Bounded Sequential Trial Loop** | Execution is strictly capped at `n_max_trials` attempts. If no candidate passes within the budget, the resampler terminates explicitly with `ResamplingFailureError` and full `trial_outcomes` telemetry. | Guarantees upper-bounded latency and token spend; makes impossible or misconfigured tasks observable rather than hanging silently. |
| **2. Independent Criterion Assessment** | A separate assessor (deterministic code verifier or independent LLM judge) evaluates `AssessmentPair(input_data, output_data)` and returns a binary `CriterionAssessment`. | Decouples generation from verification, allowing sub-millisecond deterministic checks (e.g., allergen and macro math) to enforce hard invariants with zero LLM cost. |
| **3. Absence of Material Feedback** | Failed candidate outputs and failure reasons are **never** fed back into the worker `IntelligentElement` on subsequent trials. Every attempt starts from a clean context. | Keeps per-trial token cost flat (`O(1)` prompt size per trial) and prevents **assessor/guardrail hacking**, where a generator exploits error messages to satisfy the letter of a check while violating its intent. |

### Dual Purpose: Constraining vs. Exploiting Stochasticity

The Resampler pattern serves two distinct engineering goals depending on how you configure the worker and input:

1. **Constraining Stochasticity (Reliability Mode)**: You have a strict correctness criterion (zero allergens, exact calorie and macro bounds). If a single sample succeeds with probability `p = 0.70`, then `n_max_trials = 4` independent samples raise the probability of obtaining a valid result to `1 - (1 - 0.70)^4 = 99.19%`—without touching model weights or inflating prompt context.
2. **Exploiting Stochasticity (Creative Discovery Mode)**: You intentionally *inject* controlled randomness—either via worker sampling temperature or via **Input-Stochastic Resampling** (randomly subsampling and shuffling pantry ingredients before each trial)—so the resampler explores diverse regions of the solution space until it discovers a novel output that still satisfies all baseline constraints.

### Resampler vs. Refiner: Why Absence of Material Feedback Matters

Engineers frequently confuse **Resampler** (blind repeated sampling) with **Refiner** (feedback-driven iterative revision). They solve different failure modes and have very different cost and safety profiles:

| Dimension | Resampler (Chapter 5) | Refiner (Iterative Feedback Loop) |
| :--- | :--- | :--- |
| **Feedback to Worker** | **None.** Worker receives only the original (or independently augmented) input. | **Material feedback.** Failed output and critique reasons are appended to the worker's prompt. |
| **Prompt Size Across Trials** | **Constant (`O(1)`).** Every trial uses the same compact prompt. | **Growing (`O(k)`).** Context expands with each failed draft and critique. |
| **Assessor Hacking Risk** | **Zero.** Worker cannot inspect failure diagnostics to game the verifier. | **Non-zero.** Worker may patch superficial symptoms to trick the critic while degrading quality. |
| **Best Fit** | Independent stochastic slips (occasional constraint misses, formatting glitches, creative exploration) where single-trial success probability `p` is moderate to high. | Systematic or multi-step reasoning errors where the worker will repeat the same mistake unless explicitly told *what* went wrong. |

### Agent Flow Diagram: Standard Resampler vs. Input-Stochastic Resampler

```mermaid
flowchart LR
    subgraph Std["Standard Resampler (Constrain Stochasticity)"]
        direction LR
        SIn["Original Input (DietaryProfile)"] --> SLoop{"Trial t <= n_max_trials?"}
        SLoop -- "Yes (No Feedback)" --> SWork["Worker IE (MealPlanGenerator)"]
        SWork --> SAssess["Assessor (NutritionalConstraintAssessor)"]
        SAssess --> SCheck{"Passed?"}
        SCheck -- "Yes" --> SOut["ResamplingResult (Output + Telemetry)"]
        SCheck -- "No (Discard Candidate)" --> SLoop
        SLoop -- "Exhausted" --> SErr["Raise ResamplingFailureError"]
    end

    subgraph Stoch["Input-Stochastic Resampler (Exploit Stochasticity)"]
        direction LR
        IIn["Original Input (DietaryProfile)"] --> ILoop{"Trial t <= n_max_trials?"}
        ILoop -- "Yes" --> IAug["Input Augmenter (PantrySubsetAugmenter)"]
        IAug --> IWork["Worker IE (MealPlanGenerator)"]
        IWork --> IAssess["Assessor (Evaluates vs. Original Profile + Novelty)"]
        IAssess --> ICheck{"Passed?"}
        ICheck -- "Yes" --> IOut["ResamplingResult (Novel Output + Telemetry)"]
        ICheck -- "No (Next Seeded Subset)" --> ILoop
        ILoop -- "Exhausted" --> IErr["Raise ResamplingFailureError"]
    end
```

---

## 3. Architectural Tradeoffs & The Security Guardrail Anti-Pattern

### What You Gain

- **Exponential Reliability Gains from Simple Math**: For independent trials with per-trial success probability `p`, failure probability decays geometrically as `(1 - p)^n`. Even a noisy 60% single-shot generator reaches 97.4% reliability in 4 trials.
- **Zero Context Bloat**: Because prior failures are discarded rather than appended to conversation history, token consumption scales linearly (`k * C`) rather than quadratically, and the worker never suffers from context distraction.
- **Deterministic Verification Synergy**: Pairing a stochastic LLM generator with a deterministic Python assessor (`NutritionalConstraintAssessor`) gives you the fluency of an LLM with the mathematical certainty of unit-tested code.

### What It Costs (and How to Mitigate It)

- **Expected Latency and Token Multiplier**: If a single trial succeeds with probability `p`, the expected number of sequential trials is roughly `1 / p` (capped at `n_max_trials`), and worst-case latency is `n_max_trials * T_worker`.
  - *Mitigation*: Keep `n_max_trials` tight (typically 3 to 5), use fast Flash-tier models (`gemini-2.5-flash`), and prefer deterministic code assessors so verification adds under 1 millisecond per trial.
- **Diminishing Returns When `p` Is Very Low**: If single-trial success probability is `p = 0.05`, even 5 trials yield only a 22.6% success rate.
  - *Mitigation*: Monitor `attempts_used` and `trial_outcomes` telemetry. When average attempts climb toward `n_max_trials`, improve the base prompt, decompose the task, or switch to a feedback-driven Refiner.

> [!CAUTION]
> **Anti-Pattern Warning: NEVER Wrap Security or Confidentiality Guardrails in a Resampler**
>
> Wrapping a *quality, tone, or nutritional-constraint* guardrail in `ResamplingGuardrail` is safe and effective because you want *at least one* compliant candidate.
>
> By contrast, **never** wrap a *security, access-control, PII-redaction, or prompt-injection* guardrail in a resampler. If a probabilistic security guardrail has a small false-pass rate `q` (say `q = 0.01`) on an adversarial or leaky prompt, resampling `n` times gives the unsafe payload `n` independent chances to slip through—amplifying the breach probability to `1 - (1 - q)^n` (nearly `n * q`). Security guardrails must **halt immediately** on the first violation, never retry.

---

## 4. Resampler Variants Compared

Chapter 5 introduces the core Resampler alongside two high-leverage compositions implemented in this repository:

| Variant | Class in Repository | Input Handling Across Trials | On Budget Exhaustion | Best Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **Standard Resampler** | `Resampler[InputT, OutputT]` | Exact original `input_data` passed unchanged on every trial (zero feedback). | Raises `ResamplingFailureError` with full `trial_outcomes`. | Enforcing hard deterministic or semantic invariants (allergen safety, macro bounds, schema/business rules) at code-AI interfaces. |
| **Resampling Guardrail** | `ResamplingGuardrail[InputT, PayloadT]` | Exact original `input_data` passed to stochastic worker; each candidate is gated by Chapter 4's `SequentialGuardrail`. | Returns a graceful blocked `GuardrailOutcome[PayloadT]` (preserving boundary redaction semantics). | Recovering smoothly from occasional stochastic *quality/domain* guardrail violations without crashing the caller pipeline. (Never for security guardrails.) |
| **Input-Stochastic Resampler** | `InputStochasticResampler[InputT, OutputT]` | Applies `augmenter(input_data, trial_number)` before each worker call; assessor still checks against original `input_data`. | Raises `ResamplingFailureError` with per-trial `input_summary` telemetry. | Creative exploration, menu/recipe diversity, or breaking deterministic model collapse by varying subsets of context across trials. |

---

## 5. Real-World Scenario: Allergen-Safe Meal Plan & Nutritional Constraint Optimizer

To demonstrate all three variants in a cohesive, production-realistic system, we build a **Food & Nutrition Tech** pipeline (`MealPlanOptimizer`) that generates daily meal plans (`MealPlan`) tailored to a user's `DietaryProfile` (forbidden allergens, calorie window `min_kcal..max_kcal`, minimum protein, maximum net carbs, available pantry ingredients, and prior meal history).

### End-to-End Architecture (`MealPlanOptimizer` & `ResamplingGuardrail`)

```mermaid
flowchart TD
    Profile["DietaryProfile (Allergens, Macro Bounds, Pantry, Prior Meals)"] --> Router{"Selected Optimizer Mode"}

    Router -- "Mode 1: Constraint Resampler" --> M1
    subgraph M1["Mode 1: Resampler (Hard Nutritional Constraints)"]
        RGen["MealPlanGenerator (Stochastic Structured IE)"]
        RAssess["NutritionalConstraintAssessor (Deterministic: Allergens + Macros)"]
        RGate{"All Constraints Met?"}

        RGen --> RAssess
        RAssess --> RGate
        RGate -- "No (Trial < n_max_trials, No Feedback)" --> RGen
        RGate -- "Yes" --> M1Ok["MealOptimizationReport (Succeeded + Telemetry)"]
        RGate -- "Budget Exhausted" --> M1Err["Catch ResamplingFailureError -> Failed Report"]
    end

    Router -- "Mode 2: Resampling Guardrail" --> M2
    subgraph M2["Mode 2: ResamplingGuardrail (Composes Ch 4 SequentialGuardrail)"]
        GGen["MealPlanGenerator (Stochastic Worker)"]
        SeqG["SequentialGuardrail (Backed by MealSafetyEvaluator)"]
        GGate{"Guardrail Passed?"}

        GGen --> SeqG
        SeqG --> GGate
        GGate -- "No (Trial < n_max_trials)" --> GGen
        GGate -- "Yes" --> M2Ok["GuardrailOutcome (passed=True, MealPlan)"]
        GGate -- "Budget Exhausted" --> M2Block["Graceful Blocked GuardrailOutcome (Boundary-Safe)"]
    end

    Router -- "Mode 3: Input-Stochastic Discovery" --> M3
    subgraph M3["Mode 3: InputStochasticResampler (Creative Pantry Exploration)"]
        Aug["PantrySubsetAugmenter (Seeded Subsample + Shuffle per Trial)"]
        DGen["MealPlanGenerator (Structured IE)"]
        DAssess["NutritionalConstraintAssessor (Constraints + Novelty Check)"]
        DGate{"Safe + Novel?"}

        Aug --> DGen
        DGen --> DAssess
        DAssess --> DGate
        DGate -- "No (Trial < n_max_trials, Next Seed)" --> Aug
        DGate -- "Yes" --> M3Ok["MealOptimizationReport (Novel MealPlan + Input Summaries)"]
    end
```

### Module-by-Module Deep Dive

Every class resides in its own dedicated `snake_case` module under `src/adp_patterns/patterns/resampler/`:

- **Core Resampler Abstractions**:
  - `resampler.py` (`Resampler[InputT, OutputT]`): Generic bounded sequential trial loop implementing `Element[InputT, ResamplingResult[OutputT]]`. Strictly enforces absence of material feedback and raises `ResamplingFailureError` on exhaustion.
  - `resampling_failure_error.py` (`ResamplingFailureError`): Domain exception inheriting from `ADPError`, carrying `attempts_used`, `max_trials`, and `trial_outcomes`.
  - `resampling_guardrail.py` (`ResamplingGuardrail[InputT, PayloadT]`): Composes Chapter 4's `SequentialGuardrail[PayloadT]` with bounded worker resampling. Returns `GuardrailOutcome[PayloadT]` on both pass and graceful exhaustion, preserving `GuardrailBoundary` redaction rules (`USER_FACING` vs. `INTERNAL`).
  - `input_stochastic_resampler.py` (`InputStochasticResampler[InputT, OutputT]`): Applies a trial-indexed `augmenter(input_data, trial_number)` before each worker invocation while evaluating the resulting candidate against the **original** user input via `AssessmentPair(input_data, candidate)`.
- **Food & Nutrition Tech Components**:
  - `meal_plan_generator.py` (`MealPlanGenerator`): `IntelligentElement[DietaryProfile, MealPlan]` invoking `LLMClient.generate_structured(..., MealPlan)` with `task_tag="meal_plan_generation"`.
  - `nutritional_constraint_assessor.py` (`NutritionalConstraintAssessor`): Deterministic `Element[AssessmentPair[DietaryProfile, MealPlan], CriterionAssessment]` verifying zero forbidden allergens (across both explicit allergen tags and ingredient strings), calorie window (`min_kcal..max_kcal`), minimum protein, maximum net carbs, and optional novelty (`plan.title not in profile.prior_meal_titles`).
  - `meal_safety_evaluator.py` (`MealSafetyEvaluator`): Deterministic `Element[MealPlan, GuardrailEvaluation]` adapting nutritional safety checks into Chapter 4's `GuardrailEvaluation` contract for `SequentialGuardrail`.
  - `pantry_subset_augmenter.py` (`PantrySubsetAugmenter`): Deterministic, seeded callable (`random.Random(seed + trial_number)`) that randomly subsamples and shuffles `profile.pantry_ingredients` and rotates `preferred_cuisines` per trial without shared mutable RNG state.
  - `meal_plan_optimizer.py` (`MealPlanOptimizer`): End-to-end orchestrator exposing `optimize_with_constraints`, `optimize_with_guardrail`, and `discover_novel_plan`, returning typed `MealOptimizationReport` telemetry.
- **Structured Data Models (`patterns/resampler/models/`)**:
  - `assessment_pair.py` (`AssessmentPair[InputT, OutputT]`), `criterion_assessment.py` (`CriterionAssessment`), `trial_outcome.py` (`TrialOutcome`), `resampling_result.py` (`ResamplingResult[OutputT]`), `dietary_profile.py` (`DietaryProfile`), `meal_item.py` (`MealItem`), `meal_plan.py` (`MealPlan`), and `meal_optimization_report.py` (`MealOptimizationReport`).

### Four End-to-End Scenarios Demonstrated

1. **Scenario 1 — Constraint-Enforcing Resampler (Success on Trial 3)**: A peanut-allergic athlete targets `1800..2100 kcal`, `>= 130g` protein, and `<= 55g` net carbs. Trial 1 leaks peanut sauce (rejected); Trial 2 exceeds net carbs at `78g` (rejected); Trial 3 satisfies every allergen and macro bound (accepted with `attempts_used=3`).
2. **Scenario 2 — Constraint-Enforcing Resampler (Budget Exhaustion)**: An over-constrained profile repeatedly fails within `n_max_trials=3`. `Resampler` raises `ResamplingFailureError` with all 3 `TrialOutcome` diagnostics, which `MealPlanOptimizer` surfaces cleanly in a failed `MealOptimizationReport`.
3. **Scenario 3 — Resampling Guardrail (Composing Chapter 4 `SequentialGuardrail`)**: Demonstrates `ResamplingGuardrail` recovering automatically when Trial 1 triggers a dietary guardrail violation and passing on Trial 2, plus a second case where exhausting `n_max_trials` returns a graceful blocked `GuardrailOutcome` rather than raising an unhandled exception.
4. **Scenario 4 — Input-Stochastic Creative Discovery**: `PantrySubsetAugmenter` feeds distinct seeded ingredient subsets across trials. Trial 1 reproduces a stale title already in `prior_meal_titles` (fails novelty); Trial 2 explores a fresh pantry subset and discovers a novel, allergen-safe, macro-compliant meal plan.

---

## 6. How to Run

The repository runs out-of-the-box with **zero API key required** via deterministic Mock/Demo mode (powered by `MockRule.responses` sequential trial playback in `MockLLMClient`), and switches seamlessly to live Google Gemini (`gemini-2.5-flash` via `google-genai`) when `GEMINI_API_KEY` is configured.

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
python examples/run_resampler_meal_planner.py

# Or explicitly force mock mode even if GEMINI_API_KEY is set
python examples/run_resampler_meal_planner.py --mock
```

### Option B: Live Google Gemini Mode

```bash
export GEMINI_API_KEY="your-gemini-api-key"
python examples/run_resampler_meal_planner.py
```

### Running the Test Suite

```bash
pytest tests/patterns/resampler/
```

All tests execute deterministically against `MockLLMClient` and verify:
- Strict absence of material feedback (every `LLMRequest.prompt` sent by `Resampler` across trials is byte-for-byte identical)
- Early termination on first passing trial and `ResamplingFailureError` telemetry on exhaustion
- Seamless composition of `ResamplingGuardrail` with Chapter 4's `SequentialGuardrail` (both recovery and graceful boundary-aware blocking on exhaustion)
- Seeded, reproducible pantry subsampling and novelty assessment in `InputStochasticResampler`
- Deterministic allergen detection and macro-window verification in `NutritionalConstraintAssessor`
- Full end-to-end execution of `MealPlanOptimizer` across all three Resampler modes
