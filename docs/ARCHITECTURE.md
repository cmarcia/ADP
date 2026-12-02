# Agent Design Patterns (ADP) Python Repository Architecture

## 1. Executive Summary & Design Goals

This repository is an open-source Python reference implementation and learning guide for the **Agent Design Patterns (ADP)** catalog (aligned with *Agent Design Patterns*, Peter Belcak, Manning MEAP v2). Every pattern is demonstrated through an original, production-grade industry scenario—never reusing examples from the book—and is engineered for clarity, testability, and direct citation in technical articles.

### Core Architectural Goals

1. **Zero-Cost Out-of-the-Box Execution**: Readers can run every example and test suite immediately without an API key via a deterministic `MockLLMClient` that exercises the exact same async pipelines and Pydantic v2 validation paths as live LLM calls.
2. **Pluggable Provider Boundary (Hexagonal Architecture)**: All patterns depend solely on a structural `LLMClient` protocol. The default live adapter targets Google Gemini via the current `google-genai` SDK (`client.aio`), while keeping provider details isolated from pattern logic.
3. **Strict Modularity (`one-class-per-file`)**: Every Python class resides in its own dedicated `snake_case` module. All structured data models live in dedicated `models/` subpackages with explicit `__init__.py` re-exports and `__all__`.
4. **Asyncio-First & Functional Purity**: Every processing element exposes an `async def run(...)` interface to enable native parallel fan-out (`asyncio.gather`) and non-blocking I/O. Configuration loading is explicit (`AppConfig.load()`) with zero import-time side effects.
5. **Typed Contracts Everywhere**: Modern Python 3.12+ generics (`class Element[InputT, OutputT]`) and immutable Pydantic v2 models (`ConfigDict(frozen=True)`) enforce compile-time and runtime contracts between elements.

---

## 2. System Architecture Overview

The repository follows a layered **Ports & Adapters (Hexagonal)** structure:

- **Entrypoints (`examples/`, `tests/`)**: CLI scripts and pytest suites that load configuration explicitly via `AppConfig.load()`, obtain an `LLMClient` through `LLMClientFactory`, and invoke pattern pipelines.
- **Pattern Layer (`src/adp_patterns/patterns/<pattern>/`)**: Independent subpackages implementing each Agent Design Pattern, its variants, domain-specific Pydantic models, and scenario pipelines. Patterns depend only on `core/` abstractions, never on concrete SDKs.
- **Core Domain & Port Layer (`src/adp_patterns/core/`)**: Defines the universal Agent Flow Diagram primitives (`Element`, `IntelligentElement`), the `LLMClient` protocol, shared request/response models, error hierarchy, and explicit configuration loader.
- **Infrastructure Adapters (`GeminiLLMClient`, `MockLLMClient`)**: Concrete implementations of `LLMClient` that translate `LLMRequest` objects into either live `google-genai` async API calls or deterministic rule-based mock responses.

```mermaid
flowchart TB
    subgraph Entrypoints["Entrypoints (CLI & Test Suites)"]
        CLI["CLI Example Scripts (examples/)"]
        Tests["Pytest Suites (tests/)"]
    end

    subgraph Patterns["Pattern Layer (src/adp_patterns/patterns/)"]
        ErrandPkg["errand/ (Ch 3: PR Triage Pipeline)"]
        GuardrailPkg["guardrail/ (Ch 4: Marketplace Listing Gatekeeper)"]
        ResamplerPkg["resampler/ (Ch 5: Allergen-Safe Meal Plan Optimizer)"]
        VoterPkg["voter/ (Ch 6: SOC Alert Triage Consensus)"]
        RetrieverPkg["retriever/ (Ch 7: Customs & Freight Advisory)"]
        DprPkg["dpr/ (Ch 8: Cloud SRE Outage Postmortem)"]
        RouterPkg["router/ (Ch 9: Deal Desk RFP Dispatcher)"]
    end

    subgraph Core["Core Abstractions & Ports (src/adp_patterns/core/)"]
        ElementABC["Element[InputT, OutputT] (ABC)"]
        IE["IntelligentElement[InputT, OutputT]"]
        Port["LLMClient (Protocol)"]
        Config["AppConfig.load()"]
        Factory["LLMClientFactory"]
        CoreModels["core/models/ (LLMRequest, LLMResponse, TokenUsage, MockRule)"]
    end

    subgraph Adapters["LLM Provider Adapters"]
        Gemini["GeminiLLMClient (google-genai client.aio)"]
        Mock["MockLLMClient (Deterministic Offline Mode)"]
    end

    subgraph External["External Services"]
        GeminiAPI["Google Gemini API (gemini-2.5-flash)"]
    end

    CLI --> Config
    Tests --> Config
    Config --> Factory
    Factory --> Gemini
    Factory --> Mock

    CLI --> ErrandPkg
    Tests --> ErrandPkg
    CLI --> GuardrailPkg
    Tests --> GuardrailPkg
    CLI --> ResamplerPkg
    Tests --> ResamplerPkg
    CLI --> VoterPkg
    Tests --> VoterPkg
    CLI --> RetrieverPkg
    Tests --> RetrieverPkg
    CLI --> DprPkg
    Tests --> DprPkg
    CLI --> RouterPkg
    Tests --> RouterPkg
    ErrandPkg --> ElementABC
    ErrandPkg --> IE
    GuardrailPkg --> ElementABC
    GuardrailPkg --> IE
    ResamplerPkg --> ElementABC
    ResamplerPkg --> IE
    ResamplerPkg --> GuardrailPkg
    VoterPkg --> ElementABC
    VoterPkg --> IE
    RetrieverPkg --> ElementABC
    RetrieverPkg --> IE
    DprPkg --> ElementABC
    DprPkg --> IE
    DprPkg --> VoterPkg
    DprPkg --> RetrieverPkg
    RouterPkg --> ElementABC
    RouterPkg --> IE

    IE --> Port
    Port -.-> Gemini
    Port -.-> Mock
    Gemini --> CoreModels
    Mock --> CoreModels
    Gemini --> GeminiAPI
```

---

## 3. Repository & Package Layout

Every module strictly adheres to **one class per file** and **top-level imports only**.

```text
ADP/
├── pyproject.toml
├── docker-compose.yml                              # Optional Qdrant v1.13.4 service for Retriever (--qdrant)
├── README.md
├── .env.example
├── .gitignore
├── docs/
│   ├── ARCHITECTURE.md
│   └── guides/
│       ├── 01-errand.md
│       ├── 02-guardrail.md
│       ├── 03-resampler.md
│       ├── 04-voter.md
│       ├── 05-retriever.md
│       ├── 06-decompose-process-recompose.md
│       └── 07-router.md
├── src/
│   └── adp_patterns/
│       ├── __init__.py
│       ├── core/
│       │   ├── __init__.py
│       │   ├── app_config.py                   # class AppConfig
│       │   ├── element.py                      # class Element[InputT, OutputT](ABC)
│       │   ├── intelligent_element.py          # class IntelligentElement[InputT, OutputT]
│       │   ├── llm_client.py                   # class LLMClient(Protocol)
│       │   ├── llm_client_factory.py           # class LLMClientFactory
│       │   ├── gemini_llm_client.py            # class GeminiLLMClient
│       │   ├── mock_llm_client.py              # class MockLLMClient
│       │   ├── errors/
│       │   │   ├── __init__.py
│       │   │   ├── adp_error.py                # class ADPError(Exception)
│       │   │   ├── llm_client_error.py         # class LLMClientError(ADPError)
│       │   │   └── structured_output_error.py  # class StructuredOutputError(ADPError)
│       │   └── models/
│       │       ├── __init__.py
│       │       ├── token_usage.py              # class TokenUsage(BaseModel)
│       │       ├── llm_request.py              # class LLMRequest(BaseModel)
│       │       ├── llm_response.py             # class LLMResponse(BaseModel)
│       │       └── mock_rule.py                # class MockRule(BaseModel)
│       └── patterns/
│           ├── __init__.py
│           └── errand/
│               ├── __init__.py
│               ├── errand.py                       # class Errand[InputT, OutputT]
│               ├── structured_extraction_errand.py # class StructuredExtractionErrand[SchemaT]
│               ├── persona_errand.py               # class PersonaErrand
│               ├── reflection_errand.py            # class ReflectionErrand
│               ├── compaction_errand.py            # class CompactionErrand
│               ├── editing_errand.py               # class EditingErrand
│               ├── editing_pipeline.py             # class EditingPipeline
│               ├── pr_triage_pipeline.py           # class PRTriagePipeline
│               ├── mock_rules.py                   # Pure factory function: build_pr_triage_mock_rules()
│               └── models/
│                   ├── __init__.py
│                   ├── risk_level.py               # class RiskLevel(StrEnum)
│                   ├── pull_request_input.py       # class PullRequestInput(BaseModel)
│                   ├── pull_request_metadata.py    # class PullRequestMetadata(BaseModel)
│                   ├── persona_review.py           # class PersonaReview(BaseModel)
│                   ├── reflection_input.py         # class ReflectionInput(BaseModel)
│                   ├── reflection_verdict.py       # class ReflectionVerdict(BaseModel)
│                   ├── compaction_digest.py        # class CompactionDigest(BaseModel)
│                   └── pr_triage_report.py         # class PRTriageReport(BaseModel)
│           └── guardrail/
│               ├── __init__.py
│               ├── guardrail.py                    # class Guardrail[ControlT, PayloadT](ABC)
│               ├── sequential_guardrail.py         # class SequentialGuardrail[PayloadT]
│               ├── parallel_guardrail.py           # class ParallelGuardrail[ControlT, PayloadT]
│               ├── streaming_guardrail.py          # class StreamingGuardrail
│               ├── external_tool_guardrail.py      # class ExternalToolGuardrail[ToolInputT, ToolOutputT]
│               ├── policy_judge_element.py         # class PolicyJudgeElement[InputT]
│               ├── catalog_tool_validator.py       # class CatalogToolValidator
│               ├── catalog_publish_tool.py         # class CatalogPublishTool
│               ├── listing_copy_generator.py       # class ListingCopyGenerator
│               ├── listing_compliance_gatekeeper.py # class ListingComplianceGatekeeper
│               ├── mock_rules.py                   # Pure factory function: build_guardrail_mock_rules()
│               └── models/
│                   ├── __init__.py
│                   ├── guardrail_boundary.py       # class GuardrailBoundary(StrEnum)
│                   ├── guardrail_evaluation.py     # class GuardrailEvaluation(BaseModel)
│                   ├── guardrail_outcome.py        # class GuardrailOutcome[PayloadT](BaseModel)
│                   ├── parallel_guardrail_input.py # class ParallelGuardrailInput[ControlT, PayloadT](BaseModel)
│                   ├── stream_chunk.py             # class StreamChunk(BaseModel)
│                   ├── seller_listing_submission.py # class SellerListingSubmission(BaseModel)
│                   ├── generated_listing_copy.py   # class GeneratedListingCopy(BaseModel)
│                   ├── catalog_publish_request.py  # class CatalogPublishRequest(BaseModel)
│                   ├── catalog_publish_receipt.py  # class CatalogPublishReceipt(BaseModel)
│                   └── compliance_pipeline_result.py # class CompliancePipelineResult(BaseModel)
│           └── resampler/
│               ├── __init__.py
│               ├── resampling_failure_error.py     # class ResamplingFailureError(ADPError)
│               ├── resampler.py                    # class Resampler[InputT, OutputT]
│               ├── resampling_guardrail.py         # class ResamplingGuardrail[InputT, PayloadT]
│               ├── input_stochastic_resampler.py   # class InputStochasticResampler[InputT, OutputT]
│               ├── nutritional_constraint_assessor.py # class NutritionalConstraintAssessor
│               ├── meal_safety_evaluator.py        # class MealSafetyEvaluator
│               ├── pantry_subset_augmenter.py      # class PantrySubsetAugmenter
│               ├── meal_plan_generator.py          # class MealPlanGenerator
│               ├── meal_plan_optimizer.py          # class MealPlanOptimizer
│               ├── mock_rules.py                   # Pure factory function: build_resampler_mock_rules()
│               └── models/
│                   ├── __init__.py
│                   ├── assessment_pair.py          # class AssessmentPair[InputT, OutputT](BaseModel)
│                   ├── criterion_assessment.py     # class CriterionAssessment(BaseModel)
│                   ├── trial_outcome.py            # class TrialOutcome(BaseModel)
│                   ├── resampling_result.py        # class ResamplingResult[OutputT](BaseModel)
│                   ├── dietary_profile.py          # class DietaryProfile(BaseModel)
│                   ├── meal_item.py                # class MealItem(BaseModel)
│                   ├── meal_plan.py                # class MealPlan(BaseModel)
│                   └── meal_optimization_report.py # class MealOptimizationReport(BaseModel)
│           └── voter/
│               ├── __init__.py
│               ├── voter.py                        # class Voter[InputT, VoteT, ResultT]
│               ├── committee_voter.py              # class CommitteeVoter[InputT, VoteT, ResultT]
│               ├── divergent_committee_voter.py    # class DivergentCommitteeVoter[InputT, FindingT, ResultT]
│               ├── reconciliation.py               # Pure deterministic reconciliation & Shannon entropy functions
│               ├── triage_analyst_element.py       # class TriageAnalystElement
│               ├── network_forensics_judge.py      # class NetworkForensicsJudge
│               ├── identity_access_judge.py        # class IdentityAccessJudge
│               ├── cloud_runtime_judge.py          # class CloudRuntimeJudge
│               ├── attack_vector_hunter.py         # class AttackVectorHunter
│               ├── blast_radius_assessor.py        # class BlastRadiusAssessor
│               ├── compliance_notifier.py          # class ComplianceNotifier
│               ├── soc_alert_triage_engine.py      # class SOCAlertTriageEngine
│               ├── mock_rules.py                   # Pure factory function: build_voter_mock_rules()
│               └── models/
│                   ├── __init__.py
│                   ├── alert_severity.py           # class AlertSeverity(StrEnum)
│                   ├── containment_action.py       # class ContainmentAction(StrEnum)
│                   ├── security_alert.py           # class SecurityAlert(BaseModel)
│                   ├── alert_vote.py               # class AlertVote(BaseModel)
│                   ├── majority_vote_result.py     # class MajorityVoteResult[VoteT](BaseModel)
│                   ├── risk_score_vote.py          # class RiskScoreVote(BaseModel)
│                   ├── committee_score_result.py   # class CommitteeScoreResult(BaseModel)
│                   ├── specialist_finding.py       # class SpecialistFinding(BaseModel)
│                   ├── divergent_findings_report.py # class DivergentFindingsReport(BaseModel)
│                   └── soc_triage_report.py        # class SOCTriageReport(BaseModel)
│           └── retriever/
│               ├── __init__.py
│               ├── embedding_provider.py           # class EmbeddingProvider(Protocol)
│               ├── hash_semantic_embedder.py       # class HashSemanticEmbedder
│               ├── gemini_embedder.py              # class GeminiEmbedder (google-genai aio embed_content)
│               ├── vector_store.py                 # class VectorStore(Protocol)
│               ├── in_memory_vector_store.py       # class InMemoryVectorStore
│               ├── qdrant_vector_store.py          # class QdrantVectorStore (stdlib REST -> Qdrant :6333)
│               ├── bm25_sparse_index.py            # class BM25SparseIndex (Pure Python Okapi BM25)
│               ├── fusion.py                       # Pure functions: reciprocal_rank_fusion(), cosine_similarity()
│               ├── relevance_reranker.py           # class RelevanceReranker
│               ├── retriever.py                    # class Retriever (3-Stage Dense Pipeline)
│               ├── hybrid_retriever.py             # class HybridRetriever (Concurrent Dense + BM25 + RRF)
│               ├── retrieval_relevance_evaluator.py # class RetrievalRelevanceEvaluator
│               ├── query_reformulator_element.py   # class QueryReformulatorElement
│               ├── resampling_retriever.py         # class ResamplingRetriever (Active Retrieve-Eval-Reformulate)
│               ├── customs_advisory_element.py     # class CustomsAdvisoryElement
│               ├── supply_chain_advisory_engine.py # class SupplyChainAdvisoryEngine
│               ├── corpus.py                       # Pure factory function: build_logistics_corpus()
│               ├── mock_rules.py                   # Pure factory function: build_retriever_mock_rules()
│               └── models/
│                   ├── __init__.py
│                   ├── document_category.py        # class DocumentCategory(StrEnum)
│                   ├── knowledge_document.py       # class KnowledgeDocument(BaseModel)
│                   ├── retrieval_query.py          # class RetrievalQuery(BaseModel)
│                   ├── retrieved_document.py       # class RetrievedDocument(BaseModel)
│                   ├── retrieval_result.py         # class RetrievalResult(BaseModel)
│                   ├── rerank_judgment.py          # class RerankJudgment(BaseModel)
│                   ├── rerank_batch_output.py      # class RerankBatchOutput(BaseModel)
│                   ├── relevance_assessment.py     # class RelevanceAssessment(BaseModel)
│                   ├── query_reformulation.py      # class QueryReformulation(BaseModel)
│                   ├── shipment_advisory_request.py # class ShipmentAdvisoryRequest(BaseModel)
│                   ├── customs_advisory.py         # class CustomsAdvisory(BaseModel)
│                   └── supply_chain_advisory_report.py # class SupplyChainAdvisoryReport(BaseModel)
│           └── dpr/
│               ├── __init__.py
│               ├── dpr.py                          # class DPR[InputT, FragmentT, IntermediateT, OutputT]
│               ├── decompose_voter.py              # class DecomposeVoter[InputT, FragmentT, VoteT, ResultT]
│               ├── decompose_retriever.py          # class DecomposeRetriever[InputT, FragmentT]
│               ├── retriever_process_recompose.py  # class RetrieverProcessRecompose[IntermediateT, OutputT]
│               ├── telemetry_decomposer.py         # class TelemetryDecomposer
│               ├── fragment_analyzer_element.py    # class FragmentAnalyzerElement
│               ├── postmortem_recomposer_element.py # class PostmortemRecomposerElement
│               ├── root_cause_voter_element.py     # class RootCauseVoterElement
│               ├── runbook_analyzer_element.py     # class RunbookAnalyzerElement
│               ├── remediation_recomposer_element.py # class RemediationRecomposerElement
│               ├── outage_postmortem_engine.py     # class OutagePostmortemEngine
│               ├── telemetry_fixture.py            # Pure factory function: build_sample_outage_request()
│               ├── runbook_corpus.py               # Pure factory function: build_sre_runbook_corpus()
│               ├── mock_rules.py                   # Pure factory function: build_dpr_mock_rules()
│               └── models/
│                   ├── __init__.py
│                   ├── telemetry_modality.py       # class TelemetryModality(StrEnum)
│                   ├── root_cause_domain.py        # class RootCauseDomain(StrEnum)
│                   ├── telemetry_event.py          # class TelemetryEvent(BaseModel)
│                   ├── incident_telemetry_bundle.py # class IncidentTelemetryBundle(BaseModel)
│                   ├── telemetry_fragment.py       # class TelemetryFragment(BaseModel)
│                   ├── fragment_finding.py         # class FragmentFinding(BaseModel)
│                   ├── postmortem_synthesis.py     # class PostmortemSynthesis(BaseModel)
│                   ├── root_cause_vote.py          # class RootCauseVote(BaseModel)
│                   ├── decompose_retrieval_request.py # class DecomposeRetrievalRequest[InputT](BaseModel)
│                   ├── runbook_action_extract.py   # class RunbookActionExtract(BaseModel)
│                   ├── remediation_plan.py         # class RemediationPlan(BaseModel)
│                   ├── outage_analysis_request.py  # class OutageAnalysisRequest(BaseModel)
│                   └── outage_postmortem_report.py # class OutagePostmortemReport(BaseModel)
│           └── router/
│               ├── __init__.py
│               ├── unknown_route_error.py          # class UnknownRouteError(ADPError)
│               ├── routing_cycle_error.py          # class RoutingCycleError(ADPError)
│               ├── routing_ttl_exceeded_error.py   # class RoutingTTLExceededError(ADPError)
│               ├── router.py                       # class Router[InputT, OutputT]
│               ├── multi_layered_router.py         # class MultiLayeredRouter[InputT, OutputT]
│               ├── ensemble_router.py              # class EnsembleRouter[InputT, OutputT, ReconciledT]
│               ├── proximity_router.py             # class ProximityRouter[InputT, OutputT]
│               ├── route_selector_element.py       # class RouteSelectorElement
│               ├── ranked_route_selector_element.py # class RankedRouteSelectorElement
│               ├── pricing_desk_specialist.py      # class PricingDeskSpecialist
│               ├── security_questionnaire_specialist.py # class SecurityQuestionnaireSpecialist
│               ├── legal_msa_specialist.py         # class LegalMSASpecialist
│               ├── solutions_architect_specialist.py # class SolutionsArchitectSpecialist
│               ├── ensemble_rfp_reconciler.py      # class EnsembleRFPReconciler
│               ├── deal_desk_dispatcher.py         # class DealDeskDispatcher
│               ├── rfp_fixtures.py                 # Pure factory function: build_sample_deal_desk_requests()
│               ├── mock_rules.py                   # Pure factory function: build_router_mock_rules()
│               └── models/
│                   ├── __init__.py
│                   ├── deal_desk_domain.py         # class DealDeskDomain(StrEnum)
│                   ├── rfp_request.py              # class RFPRequest(BaseModel)
│                   ├── route_decision.py           # class RouteDecision(BaseModel)
│                   ├── ranked_route_decision.py    # class RankedRouteDecision(BaseModel)
│                   ├── routed_response.py          # class RoutedResponse[OutputT](BaseModel)
│                   ├── specialist_dispatch_result.py # class SpecialistDispatchResult[OutputT](BaseModel)
│                   ├── ensemble_route_result.py    # class EnsembleRouteResult[OutputT, ReconciledT](BaseModel)
│                   ├── proximity_envelope.py       # class ProximityEnvelope[InputT](BaseModel)
│                   ├── proximity_route_result.py   # class ProximityRouteResult[OutputT](BaseModel)
│                   ├── specialist_response.py      # class SpecialistResponse(BaseModel)
│                   ├── reconciled_rfp_response.py  # class ReconciledRFPResponse(BaseModel)
│                   └── deal_desk_dispatch_report.py # class DealDeskDispatchReport(BaseModel)
├── examples/
│   ├── run_errand_pr_triage.py
│   ├── run_guardrail_marketplace.py
│   ├── run_resampler_meal_planner.py
│   ├── run_voter_soc_triage.py
│   ├── run_retriever_logistics.py
│   ├── run_dpr_sre_postmortem.py
│   └── run_router_deal_desk.py
└── tests/
    ├── conftest.py
    ├── core/
    │   ├── test_app_config.py
    │   ├── test_llm_client_factory.py
    │   └── test_mock_llm_client.py
    └── patterns/
        ├── errand/
        │   ├── test_errand_core.py
        │   ├── test_errand_variants.py
        │   └── test_pr_triage_pipeline.py
        ├── guardrail/
        │   ├── test_guardrail_core.py
        │   ├── test_streaming_and_tool_guardrails.py
        │   └── test_listing_compliance_gatekeeper.py
        ├── resampler/
        │   ├── test_resampler_core.py
        │   ├── test_resampling_guardrail_and_stochastic.py
        │   └── test_meal_plan_optimizer.py
        ├── voter/
        │   ├── test_voter_core.py
        │   ├── test_committee_and_divergent_voters.py
        │   └── test_soc_alert_triage_engine.py
        ├── retriever/
        │   ├── test_retriever_core.py
        │   ├── test_hybrid_and_resampling_retrievers.py
        │   └── test_supply_chain_advisory_engine.py
        ├── dpr/
        │   ├── test_dpr_core.py
        │   ├── test_dpr_compositional_variants.py
        │   └── test_outage_postmortem_engine.py
        └── router/
            ├── test_router_core.py
            ├── test_router_topologies.py
            └── test_deal_desk_dispatcher.py
```

### Dependency Direction Rules

1. `core/models/` and `core/errors/` have **zero internal dependencies** (only stdlib and Pydantic v2).
2. `core/element.py` and `core/llm_client.py` depend only on `core/models/` and stdlib `abc`/`typing`.
3. Provider adapter modules (`core/gemini_llm_client.py` and `patterns/retriever/gemini_embedder.py`) are the **only modules** permitted to import `google.genai`.
4. `patterns/<name>/` may import from `adp_patterns.core`, never from another sibling pattern unless explicitly composing a foundational pattern (e.g., later chapters composing `Errand`).
5. `examples/` and `tests/` may import from both `core` and `patterns`.

---

## 4. Core Abstractions & Contracts

### 4.1 Class Relationships

```mermaid
classDiagram
    class Element {
        <<abstract>>
        +name: str
        +run(input_data: InputT) OutputT
    }

    class IntelligentElement {
        +name: str
        +llm_client: LLMClient
        +system_instruction: str
        +task_tag: str
        +temperature: float
        +run(input_data: InputT) OutputT
    }

    class LLMClient {
        <<protocol>>
        +generate(request: LLMRequest) LLMResponse
        +generate_structured(request: LLMRequest, response_schema: type) tuple
        +aclose() None
    }

    class GeminiLLMClient {
        -client: genai.Client
        -default_model: str
        -timeout_seconds: float
        +generate(request: LLMRequest) LLMResponse
        +generate_structured(request: LLMRequest, response_schema: type) tuple
        +aclose() None
    }

    class MockLLMClient {
        -rules: tuple
        +calls: list
        +generate(request: LLMRequest) LLMResponse
        +generate_structured(request: LLMRequest, response_schema: type) tuple
        +aclose() None
    }

    class AppConfig {
        +gemini_api_key: str | None
        +model_name: str
        +use_mock: bool
        +temperature: float
        +timeout_seconds: float
        +is_mock_mode: bool
        +load(force_mock: bool, env_file: Path | None) AppConfig
    }

    class LLMClientFactory {
        +create(config: AppConfig, mock_rules: Sequence) LLMClient
    }

    Element <|-- IntelligentElement
    IntelligentElement --> LLMClient : invokes
    LLMClient <|.. GeminiLLMClient : implements
    LLMClient <|.. MockLLMClient : implements
    LLMClientFactory --> AppConfig : reads
    LLMClientFactory ..> GeminiLLMClient : creates
    LLMClientFactory ..> MockLLMClient : creates
```

### 4.2 `core/models/` Specifications

All models use Pydantic v2 with `model_config = ConfigDict(frozen=True)`.

| Module | Class | Key Fields | Purpose |
| :--- | :--- | :--- | :--- |
| `token_usage.py` | `TokenUsage` | `prompt_tokens: int`, `completion_tokens: int`, `total_tokens: int` | Tracks per-call and aggregated token consumption across pipelines. |
| `llm_request.py` | `LLMRequest` | `prompt: str`, `system_instruction: str \| None`, `task_tag: str`, `model: str \| None`, `temperature: float`, `max_output_tokens: int \| None` | Immutable, provider-agnostic request envelope. `task_tag` enables deterministic mock routing and observability tagging. |
| `llm_response.py` | `LLMResponse` | `text: str`, `model: str`, `provider: str`, `usage: TokenUsage`, `latency_ms: float` | Immutable response envelope carrying raw text output and telemetry metadata. |
| `mock_rule.py` | `MockRule` | `task_tag: str \| None`, `prompt_contains: str \| None`, `response_text: str \| None`, `responses: tuple[str, ...] \| None`, `cycle_responses: bool` | Declarative matching rule used by `MockLLMClient` to return either a fixed payload (`response_text`) or sequential trial-by-trial payloads (`responses`) for repeated identical calls (crucial for Resampler and Voter). |

#### Sequential Mock Responses (`MockRule.responses`)

Patterns such as **Resampler** (Chapter 5) and **Voter** (Chapter 6) invoke the exact same `task_tag` and identical `prompt` multiple times in a row. To test multi-trial convergence, exhaustion, and voting offline without breaking single-response rules, `MockRule` supports an optional `responses: tuple[str, ...] | None = None` field alongside `response_text: str | None = None` (validated so at least one is provided and `responses`, when set, is non-empty) plus `cycle_responses: bool = False`. `MockLLMClient` tracks per-rule match counts (`_rule_hit_counts: dict[int, int]`): each matching call advances to the next entry in `responses`, clamping at the final entry when `cycle_responses=False` or wrapping modulo `len(responses)` when `cycle_responses=True`. Existing `MockRule(task_tag=..., response_text=...)` definitions remain 100% backward compatible.

### 4.3 `GeminiLLMClient` & Current `google-genai` Async Usage

The live adapter uses the official **`google-genai`** SDK (replacing the deprecated `google-generativeai` package) and defaults to `gemini-2.5-flash`.

Key verified SDK mechanics enforced by `GeminiLLMClient`:

1. **Client Initialization**: `self._client = genai.Client(api_key=api_key)`.
2. **Native Async Interface**: All generation calls use `await self._client.aio.models.generate_content(...)` so concurrent `Errand` subtasks execute without blocking the event loop.
3. **Generation Config & System Instructions**: Parameters are passed through `types.GenerateContentConfig(system_instruction=..., temperature=..., max_output_tokens=...)`.
4. **Native Structured Outputs**: `generate_structured(...)` sets `response_mime_type="application/json"` and `response_schema=response_schema` in `types.GenerateContentConfig`. The SDK parses and validates the response into `response.parsed`; `GeminiLLMClient` verifies the instance type (falling back to `response_schema.model_validate_json(response.text)` if needed) and raises `StructuredOutputError` on schema violation.
5. **Token Telemetry**: `response.usage_metadata` (`prompt_token_count`, `candidates_token_count`, `total_token_count`) is mapped into `TokenUsage`.
6. **Clean Resource Shutdown**: `await self._client.aio.aclose()` is exposed via `aclose()` and async context manager (`__aenter__` / `__aexit__`) to prevent unclosed `httpx` / `aiohttp` transport warnings.

### 4.4 `AppConfig.load()` & Zero Import Side-Effects

Importing `adp_patterns` or `adp_patterns.core` never reads environment variables, touches the filesystem, or initializes network clients. Callers explicitly invoke:

```python
config = AppConfig.load(force_mock=args.mock)
client = LLMClientFactory.create(config, mock_rules=build_pr_triage_mock_rules())
```

Selection precedence for Mock vs. Live mode:

1. `force_mock=True` (e.g., CLI `--mock` flag) -> `MockLLMClient`.
2. `ADP_USE_MOCK=true` in environment / `.env` -> `MockLLMClient`.
3. `GEMINI_API_KEY` missing or empty -> `MockLLMClient` (graceful zero-cost default).
4. `GEMINI_API_KEY` present and mock not forced -> `GeminiLLMClient`.

---

## 5. Architecture Decision Records (ADRs)

### ADR-0001: Hexagonal `LLMClient` Protocol Over Framework Lock-In

- **Context**: Agent frameworks (LangChain, CrewAI, AutoGen) introduce heavy abstractions that obscure the underlying Agent Design Patterns and break frequently across minor versions.
- **Decision**: Implement patterns directly on top of a minimal `LLMClient` Python `Protocol` with thin adapters (`GeminiLLMClient`, `MockLLMClient`).
- **Consequences**: Patterns remain readable in under 80 lines of pure Python, are trivially testable, and can be ported to OpenAI, Anthropic, or local vLLM backends by adding a single adapter file.

### ADR-0002: Deterministic Mock Mode With Full Pydantic Validation

- **Context**: Readers discovering the repository via technical articles should be able to execute every pipeline immediately without provisioning billing or API keys.
- **Decision**: Ship each pattern with a `mock_rules.py` factory feeding `MockLLMClient`. In `generate_structured`, `MockLLMClient` validates JSON payloads through the exact Pydantic v2 `response_schema.model_validate_json(...)` path used in production.
- **Consequences**: Offline demos exercise real serialization, schema validation, concurrency (`asyncio.gather`), and error paths with zero API cost.

### ADR-0003: Strict `one-class-per-file` & Dedicated `models/` Packages

- **Context**: Learning repositories often devolve into monolithic `utils.py` or `models.py` files that make navigating patterns difficult.
- **Decision**: Enforce one class per `snake_case` module and group all data contracts in `models/` subpackages with explicit `__all__` re-exports.
- **Consequences**: Higher file count, offset by crystal-clear ownership, clean diffs when adding new chapters, and direct 1-to-1 links between documentation and source files.

---

## 6. MEAP v2 Elementary Patterns Roadmap (Chapters 3-9)

Every pattern in the repository uses a distinct, original real-world industry scenario with zero overlap with examples in *Agent Design Patterns*.

| # | Chapter | Pattern Name | Package Path | Industry Domain | Original Real-World Scenario | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Ch 3 | **Errand** | `patterns/errand/` | DevOps / Software Engineering | Automated Pull Request Triage & Customer Release Notes Pipeline | Implemented |
| 2 | Ch 4 | **Guardrail** | `patterns/guardrail/` | E-Commerce / Marketplace Trust & Safety | Seller Listing & Promotional Claim Compliance Gatekeeper | Implemented |
| 3 | Ch 5 | **Resampler** | `patterns/resampler/` | Food & Nutrition Tech | Allergen-Safe Meal Plan & Nutritional Constraint Optimizer | Implemented |
| 4 | Ch 6 | **Voter** | `patterns/voter/` | Cybersecurity / SOC Operations | Multi-Analyst Threat Alert Severity & Containment Consensus | Implemented |
| 5 | Ch 7 | **Retriever** | `patterns/retriever/` | Global Logistics & Supply Chain | Customs HS-Code Classification & Freight Disruption Advisory | Implemented |
| 6 | Ch 8 | **Decompose-Process-Recompose (DPR)** | `patterns/dpr/` | Cloud SRE / Observability | Distributed Microservices Outage Postmortem & Telemetry Synthesizer | Implemented |
| 7 | Ch 9 | **Router** | `patterns/router/` | Enterprise SaaS RevOps / Deal Desk | Inbound RFP & Procurement Request Dispatcher | Implemented |

---

## 7. Packaging & Toolchain Standards

- **Python Version**: `>=3.12` (leveraging PEP 695 generic syntax and `StrEnum`).
- **Build System**: `hatchling` via `pyproject.toml` with `src/` layout (`src/adp_patterns`).
- **Core Dependencies**: `google-genai>=1.0.0`, `pydantic>=2.9.0`, `python-dotenv>=1.0.1`.
- **Dev & Quality Dependencies**: `pytest>=8.3.0`, `pytest-asyncio>=0.24.0`, `ruff>=0.7.0`, `mypy>=1.12.0`.
- **Testing Strategy**: All unit and pipeline tests run deterministically against `MockLLMClient` in under 1 second, asserting concurrency behavior, context isolation, Pydantic schema enforcement, and error handling.

---

## 8. Infrastructure & Optional Docker Support

Stateful and retrieval-augmented patterns—starting with **Pattern #5 (Chapter 7: Retriever)**—follow a dual-mode infrastructure strategy:

- **Zero-Setup In-Memory Default**: Every pattern ships with a pure-Python, zero-dependency in-memory adapter (`InMemoryVectorStore` + `HashSemanticEmbedder` + `BM25SparseIndex`) so readers can run examples and `pytest` immediately without external services or API keys.
- **Optional `docker-compose.yml`**: A root-level `docker-compose.yml` defines a pinned Qdrant service (`qdrant/qdrant:v1.13.4` on port `6333` with a native `/readyz` healthcheck and persistent `qdrant_storage` volume). Readers can swap in `QdrantVectorStore` (pure stdlib REST, zero extra dependencies) via `docker compose up -d qdrant` and `python examples/run_retriever_logistics.py --qdrant`.
