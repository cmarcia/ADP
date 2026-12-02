"""Explicit application configuration loader with zero import side-effects."""

import os
from pathlib import Path
from typing import Self

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.core.errors import LLMClientError

_TRUTHY_VALUES: frozenset[str] = frozenset({"1", "true", "yes", "on"})
_PROD_ENV_VALUES: frozenset[str] = frozenset({"prod", "production"})


class AppConfig(BaseModel):
    """Immutable runtime configuration loaded explicitly via AppConfig.load()."""

    model_config = ConfigDict(frozen=True)

    environment: str = "development"
    gemini_api_key: str | None = None
    model_name: str = Field(default="gemini-2.5-flash", min_length=1)
    use_mock: bool = False
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    timeout_seconds: float = Field(default=60.0, gt=0.0)

    @property
    def is_production(self) -> bool:
        """Return True when the runtime environment represents production."""
        return self.environment.strip().lower() in _PROD_ENV_VALUES

    @property
    def is_mock_mode(self) -> bool:
        """Return True when mock mode is active in non-production environments."""
        if self.is_production:
            return False
        return self.use_mock or not bool(self.gemini_api_key and self.gemini_api_key.strip())

    @classmethod
    def load(
        cls,
        *,
        force_mock: bool = False,
        env_file: Path | None = None,
    ) -> Self:
        """Load configuration from environment variables and an optional .env file."""
        if env_file is not None:
            load_dotenv(dotenv_path=env_file, override=False)
        elif Path(".env").is_file():
            load_dotenv(dotenv_path=Path(".env"), override=False)

        raw_adp_env = os.getenv("ADP_ENV", "").strip()
        raw_app_env = os.getenv("APP_ENV", "").strip()
        k_service = os.getenv("K_SERVICE", "").strip()
        cloud_run_job = os.getenv("CLOUD_RUN_JOB", "").strip()

        is_prod_env = (
            raw_adp_env.lower() in _PROD_ENV_VALUES
            or raw_app_env.lower() in _PROD_ENV_VALUES
            or bool(k_service)
            or bool(cloud_run_job)
        )
        if is_prod_env:
            environment = "production"
        elif raw_adp_env:
            environment = raw_adp_env
        elif raw_app_env:
            environment = raw_app_env
        else:
            environment = "development"

        raw_key = os.getenv("GEMINI_API_KEY", "").strip()
        gemini_api_key = raw_key if raw_key else None

        model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
        env_use_mock = os.getenv("ADP_USE_MOCK", "false").strip().lower() in _TRUTHY_VALUES
        use_mock = force_mock or env_use_mock

        if is_prod_env and use_mock:
            raise LLMClientError("Mock mode is strictly forbidden in production environments.")

        if is_prod_env and not gemini_api_key:
            raise LLMClientError("GEMINI_API_KEY is required in production environments.")

        raw_temp = os.getenv("ADP_TEMPERATURE", "0.2").strip()
        temperature = float(raw_temp) if raw_temp else 0.2

        raw_timeout = os.getenv("ADP_TIMEOUT_SECONDS", "60.0").strip()
        timeout_seconds = float(raw_timeout) if raw_timeout else 60.0

        return cls(
            environment=environment,
            gemini_api_key=gemini_api_key,
            model_name=model_name,
            use_mock=use_mock,
            temperature=temperature,
            timeout_seconds=timeout_seconds,
        )
