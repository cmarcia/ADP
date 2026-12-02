"""Unit tests for LLMClientFactory adapter selection and production safety guards."""

from pathlib import Path

import pytest

from adp_patterns.core import (
    ADPError,
    AppConfig,
    GeminiLLMClient,
    LLMClient,
    LLMClientError,
    LLMClientFactory,
    MockLLMClient,
    MockRule,
    StructuredOutputError,
)


def test_factory_returns_mock_client_in_mock_mode() -> None:
    config = AppConfig(gemini_api_key=None, use_mock=False)
    rules = (MockRule(task_tag="ping", response_text="pong"),)

    client = LLMClientFactory.create(config, mock_rules=rules)

    assert isinstance(client, MockLLMClient)
    assert isinstance(client, LLMClient)


def test_factory_returns_mock_client_for_whitespace_key_in_development() -> None:
    config = AppConfig(environment="development", gemini_api_key="   ", use_mock=False)

    client = LLMClientFactory.create(config)

    assert isinstance(client, MockLLMClient)


def test_factory_returns_mock_client_for_explicit_mock_in_staging() -> None:
    config = AppConfig(environment="staging", gemini_api_key="valid-key", use_mock=True)

    client = LLMClientFactory.create(config)

    assert isinstance(client, MockLLMClient)


def test_factory_returns_gemini_client_when_live_configured() -> None:
    config = AppConfig(gemini_api_key="fake-live-key", use_mock=False)

    client = LLMClientFactory.create(config)

    assert isinstance(client, GeminiLLMClient)
    assert isinstance(client, LLMClient)


def test_factory_returns_gemini_client_in_production_with_valid_key(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    for name in ("ADP_ENV", "APP_ENV", "K_SERVICE", "CLOUD_RUN_JOB", "ADP_USE_MOCK"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ADP_ENV", "production")
    monkeypatch.setenv("GEMINI_API_KEY", "valid-prod-key")
    empty_env = tmp_path / ".env"
    empty_env.write_text("", encoding="utf-8")

    config = AppConfig.load(env_file=empty_env)
    client = LLMClientFactory.create(config)

    assert config.is_production is True
    assert config.is_mock_mode is False
    assert isinstance(client, GeminiLLMClient)


@pytest.mark.parametrize("environment", ["production", "prod", "  PROD  "])
@pytest.mark.parametrize("api_key", [None, "", "   "])
def test_factory_blocks_direct_production_config_without_api_key(
    environment: str,
    api_key: str | None,
) -> None:
    config = AppConfig(environment=environment, gemini_api_key=api_key, use_mock=False)

    with pytest.raises(LLMClientError, match="GEMINI_API_KEY is required in production"):
        LLMClientFactory.create(config)


@pytest.mark.parametrize("environment", ["production", "prod", "  PROD  "])
@pytest.mark.parametrize("api_key", [None, "secret-prod-key-never-echo"])
def test_factory_blocks_direct_production_config_with_mock_enabled(
    environment: str,
    api_key: str | None,
) -> None:
    config = AppConfig(environment=environment, gemini_api_key=api_key, use_mock=True)

    with pytest.raises(
        LLMClientError,
        match="Mock mode is strictly forbidden in production",
    ) as exc_info:
        LLMClientFactory.create(config)

    if api_key is not None:
        assert api_key not in str(exc_info.value)


def test_error_hierarchy_inherits_from_adp_error() -> None:
    assert issubclass(LLMClientError, ADPError)
    assert issubclass(StructuredOutputError, ADPError)
