import pytest
from pydantic import ValidationError

from diarra.core.config import Settings, get_settings


@pytest.fixture
def required_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DIARRA_DATABASE_URL", "postgresql+asyncpg://u:p@localhost:5432/diarra")
    monkeypatch.setenv("DIARRA_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("DIARRA_JWT_SECRET", "test-secret")
    monkeypatch.setenv("DIARRA_MCP_RESOURCE_URI", "http://localhost:8001/mcp")
    monkeypatch.setenv("DIARRA_MCP_AUTH_ISSUER", "http://localhost:8080/realms/diarra")
    monkeypatch.setenv(
        "DIARRA_MCP_AUTH_JWKS_URL",
        "http://localhost:8080/realms/diarra/protocol/openid-connect/certs",
    )


def test_settings_loads_required_fields_from_env(required_env: None) -> None:
    settings = Settings()

    assert settings.database_url == "postgresql+asyncpg://u:p@localhost:5432/diarra"
    assert settings.redis_url == "redis://localhost:6379/0"
    assert settings.jwt_secret == "test-secret"


def test_settings_defaults(required_env: None) -> None:
    settings = Settings()

    assert settings.env == "development"
    assert settings.log_level == "INFO"
    assert settings.access_token_ttl_minutes == 15
    assert settings.refresh_token_ttl_days == 30
    assert settings.upload_backend == "local"
    assert settings.upload_max_bytes == 10_485_760
    assert settings.otel_enabled is False


def test_settings_missing_required_field_raises() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_get_settings_is_cached(required_env: None) -> None:
    get_settings.cache_clear()

    assert get_settings() is get_settings()
