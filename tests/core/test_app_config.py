"""Unit tests for AppConfig explicit loading, environment detection, and mock-mode precedence."""

from pathlib import Path

import pytest

from adp_patterns.core import AppConfig, LLMClientError

_ENV_VARS_TO_CLEAR: tuple[str, ...] = (
    "ADP_ENV",
    "APP_ENV",
    "K_SERVICE",
    "CLOUD_RUN_JOB",
    "GEMINI_API_KEY",
    "ADP_USE_MOCK",
    "GEMINI_MODEL",
    "ADP_TEMPERATURE",
    "ADP_TIMEOUT_SECONDS",
)


@pytest.fixture
def clean_env_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Clear all relevant environment variables and return an empty .env file path."""
    for name in _ENV_VARS_TO_CLEAR:
        monkeypatch.delenv(name, raising=False)
    empty_env = tmp_path / ".env"
    empty_env.write_text("", encoding="utf-8")
    return empty_env


def test_app_config_defaults_to_mock_when_api_key_missing(
    clean_env_file: Path,
) -> None:
    config = AppConfig.load(env_file=clean_env_file)

    assert config.environment == "development"
    assert config.is_production is False
    assert config.gemini_api_key is None
    assert config.model_name == "gemini-2.5-flash"
    assert config.is_mock_mode is True


def test_app_config_live_mode_when_api_key_present(
    monkeypatch: pytest.MonkeyPatch,
    clean_env_file: Path,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-api-key-123")
    monkeypatch.setenv("ADP_USE_MOCK", "false")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")

    config = AppConfig.load(env_file=clean_env_file)

    assert config.environment == "development"
    assert config.is_production is False
    assert config.gemini_api_key == "test-api-key-123"
    assert config.use_mock is False
    assert config.is_mock_mode is False


def test_app_config_force_mock_overrides_api_key(
    monkeypatch: pytest.MonkeyPatch,
    clean_env_file: Path,
) -> None:
    monkeypatch.setenv("ADP_ENV", "development")
    monkeypatch.setenv("GEMINI_API_KEY", "test-api-key-123")
    monkeypatch.setenv("ADP_USE_MOCK", "false")

    config = AppConfig.load(force_mock=True, env_file=clean_env_file)

    assert config.is_production is False
    assert config.use_mock is True
    assert config.is_mock_mode is True


def test_app_config_env_use_mock_flag(
    monkeypatch: pytest.MonkeyPatch,
    clean_env_file: Path,
) -> None:
    monkeypatch.setenv("ADP_ENV", "test")
    monkeypatch.setenv("GEMINI_API_KEY", "test-api-key-123")
    monkeypatch.setenv("ADP_USE_MOCK", "true")

    config = AppConfig.load(env_file=clean_env_file)

    assert config.environment == "test"
    assert config.is_production is False
    assert config.use_mock is True
    assert config.is_mock_mode is True


@pytest.mark.parametrize(
    ("env_vars", "expected_env"),
    [
        ({}, "development"),
        ({"ADP_ENV": "development"}, "development"),
        ({"ADP_ENV": "test"}, "test"),
        ({"ADP_ENV": "local"}, "local"),
        ({"ADP_ENV": "staging"}, "staging"),
        ({"APP_ENV": "staging"}, "staging"),
        ({"ADP_ENV": "   ", "APP_ENV": "staging"}, "staging"),
        ({"K_SERVICE": "   ", "CLOUD_RUN_JOB": "   "}, "development"),
    ],
)
def test_non_production_environments_preserve_mock_fallback(
    monkeypatch: pytest.MonkeyPatch,
    clean_env_file: Path,
    env_vars: dict[str, str],
    expected_env: str,
) -> None:
    for key, value in env_vars.items():
        monkeypatch.setenv(key, value)

    config = AppConfig.load(env_file=clean_env_file)

    assert config.environment == expected_env
    assert config.is_production is False
    assert config.is_mock_mode is True


@pytest.mark.parametrize(
    "prod_env_vars",
    [
        {"ADP_ENV": "production"},
        {"ADP_ENV": "prod"},
        {"ADP_ENV": "  PROD  "},
        {"ADP_ENV": " Production "},
        {"APP_ENV": "production"},
        {"APP_ENV": "prod"},
        {"ADP_ENV": "development", "APP_ENV": "production"},
        {"K_SERVICE": "adp-api"},
        {"K_SERVICE": "adp-api", "ADP_ENV": "development"},
        {"CLOUD_RUN_JOB": "adp-job"},
        {"CLOUD_RUN_JOB": "adp-job", "ADP_ENV": "development", "APP_ENV": "test"},
    ],
)
@pytest.mark.parametrize("api_key_value", [None, "", "   "])
def test_production_missing_or_blank_api_key_raises_error(
    monkeypatch: pytest.MonkeyPatch,
    clean_env_file: Path,
    prod_env_vars: dict[str, str],
    api_key_value: str | None,
) -> None:
    for key, value in prod_env_vars.items():
        monkeypatch.setenv(key, value)
    if api_key_value is not None:
        monkeypatch.setenv("GEMINI_API_KEY", api_key_value)

    with pytest.raises(LLMClientError, match="GEMINI_API_KEY is required in production"):
        AppConfig.load(env_file=clean_env_file)


@pytest.mark.parametrize(
    "prod_env_vars",
    [
        {"ADP_ENV": "production"},
        {"ADP_ENV": "prod"},
        {"ADP_ENV": "  PROD  "},
        {"APP_ENV": "production"},
        {"K_SERVICE": "adp-api"},
        {"K_SERVICE": "adp-api", "ADP_ENV": "development"},
        {"CLOUD_RUN_JOB": "adp-job"},
    ],
)
@pytest.mark.parametrize("trigger", ["force_mock", "env_flag"])
def test_production_mock_mode_raises_error_even_with_valid_key(
    monkeypatch: pytest.MonkeyPatch,
    clean_env_file: Path,
    prod_env_vars: dict[str, str],
    trigger: str,
) -> None:
    secret_key = "super-secret-prod-key-do-not-leak"
    for key, value in prod_env_vars.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("GEMINI_API_KEY", secret_key)

    if trigger == "env_flag":
        monkeypatch.setenv("ADP_USE_MOCK", "true")

    with pytest.raises(
        LLMClientError,
        match="Mock mode is strictly forbidden in production",
    ) as exc_info:
        AppConfig.load(force_mock=(trigger == "force_mock"), env_file=clean_env_file)

    assert secret_key not in str(exc_info.value)


def test_production_mock_mode_with_missing_key_reports_mock_forbidden(
    monkeypatch: pytest.MonkeyPatch,
    clean_env_file: Path,
) -> None:
    monkeypatch.setenv("ADP_ENV", "production")

    with pytest.raises(
        LLMClientError,
        match="Mock mode is strictly forbidden in production",
    ):
        AppConfig.load(force_mock=True, env_file=clean_env_file)


@pytest.mark.parametrize(
    "prod_env_vars",
    [
        {"ADP_ENV": "production"},
        {"ADP_ENV": "prod"},
        {"APP_ENV": "prod"},
        {"K_SERVICE": "adp-api", "ADP_ENV": "development"},
        {"CLOUD_RUN_JOB": "adp-job", "ADP_ENV": "development"},
    ],
)
def test_production_valid_configuration_loads_live_mode(
    monkeypatch: pytest.MonkeyPatch,
    clean_env_file: Path,
    prod_env_vars: dict[str, str],
) -> None:
    for key, value in prod_env_vars.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("GEMINI_API_KEY", "valid-prod-key")

    config = AppConfig.load(env_file=clean_env_file)

    assert config.environment == "production"
    assert config.is_production is True
    assert config.use_mock is False
    assert config.is_mock_mode is False
    assert config.gemini_api_key == "valid-prod-key"


def test_is_mock_mode_never_true_in_production_on_direct_instantiation() -> None:
    missing_key_prod = AppConfig(environment="production", gemini_api_key=None)
    forced_mock_prod = AppConfig(environment="  PROD  ", use_mock=True, gemini_api_key="test-key")
    blank_key_dev = AppConfig(environment="development", gemini_api_key="   ")

    assert missing_key_prod.is_production is True
    assert missing_key_prod.is_mock_mode is False
    assert forced_mock_prod.is_production is True
    assert forced_mock_prod.is_mock_mode is False
    assert blank_key_dev.is_production is False
    assert blank_key_dev.is_mock_mode is True
