from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DIARRA_", env_file=".env", extra="ignore")

    env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    database_url: str
    redis_url: str

    jwt_secret: str
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30

    mcp_resource_uri: str
    mcp_auth_issuer: str
    mcp_auth_jwks_url: str

    upload_backend: Literal["local", "s3"] = "local"
    upload_dir: str = "./var/uploads"
    upload_max_bytes: int = 10_485_760

    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
