"""Factory selecting MockLLMClient or GeminiLLMClient from AppConfig."""

from collections.abc import Sequence

from adp_patterns.core.app_config import AppConfig
from adp_patterns.core.errors import LLMClientError
from adp_patterns.core.gemini_llm_client import GeminiLLMClient
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.core.mock_llm_client import MockLLMClient
from adp_patterns.core.models import MockRule


class LLMClientFactory:
    """Constructs the appropriate LLMClient adapter based on AppConfig."""

    @staticmethod
    def create(
        config: AppConfig,
        mock_rules: Sequence[MockRule] = (),
    ) -> LLMClient:
        """Return MockLLMClient in mock mode, or GeminiLLMClient when live."""
        if config.is_production and config.use_mock:
            raise LLMClientError("Mock mode is strictly forbidden in production environments.")

        if config.is_production and not (config.gemini_api_key and config.gemini_api_key.strip()):
            raise LLMClientError("GEMINI_API_KEY is required in production environments.")

        if config.is_mock_mode:
            return MockLLMClient(
                rules=mock_rules,
                default_model=f"mock-{config.model_name}",
            )

        if not (config.gemini_api_key and config.gemini_api_key.strip()):
            raise LLMClientError("Cannot instantiate GeminiLLMClient without gemini_api_key.")

        return GeminiLLMClient(
            api_key=config.gemini_api_key.strip(),
            default_model=config.model_name,
            timeout_seconds=config.timeout_seconds,
        )
