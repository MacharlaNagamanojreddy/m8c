"""Application settings, loaded from environment variables (and backend/.env in development).

Every value that differs between machines or is secret lives here. Nothing secret is
hard-coded: the JWT secret has a development-only default that is refused in production.
"""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEV_JWT_SECRET = "dev-only-insecure-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    app_name: str = "M8C"
    app_version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    # Persistence
    database_url: str = (
        "postgresql+psycopg://abp_user:abp_password@localhost:5432/agentic_automation"
    )
    database_echo: bool = False
    # Optional in Milestone 1: background jobs and rate limiting use it from later milestones.
    redis_url: str | None = None

    # Security
    jwt_secret_key: SecretStr = SecretStr(DEV_JWT_SECRET)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=60, ge=5, le=24 * 60)

    # Account email (password reset, address verification). Uses the SMTP settings below.
    # Links point here; never taken from the request's Host header, which a caller controls.
    app_base_url: str = "http://localhost:8080"
    # When true, new accounts are read-only until they click the link sent to their address.
    require_email_verification: bool = False
    password_reset_minutes: int = Field(default=30, ge=5, le=24 * 60)
    email_verify_hours: int = Field(default=24, ge=1, le=7 * 24)

    # LLM. Off until configured; the planner reports "not configured" instead of faking a plan.
    llm_provider: Literal["none", "anthropic", "openrouter"] = "none"
    # Optional: when unset, the Anthropic SDK resolves credentials itself (ANTHROPIC_API_KEY or
    # an `ant auth login` profile).
    anthropic_api_key: SecretStr | None = None
    openrouter_api_key: SecretStr | None = None
    llm_model: str = "claude-opus-5-5"
    llm_timeout_seconds: float = Field(default=120.0, ge=5, le=600)
    # Extra OpenRouter models tried in order when the main one is rate limited or fails.
    llm_fallback_models: Annotated[list[str], NoDecode] = []
    llm_total_budget_seconds: float = Field(default=90.0, ge=10, le=600)
    # Safety net against surprise bills: OpenRouter models must be free unless this is set.
    llm_allow_paid_models: bool = False
    llm_max_output_tokens: int = Field(default=16000, ge=1000, le=64000)

    # Tools. Each external integration is off until configured; an unconfigured tool reports
    # "not configured" instead of pretending to work.
    search_provider: Literal["none", "tavily"] = "none"
    tavily_api_key: SecretStr | None = None
    email_provider: Literal["none", "smtp"] = "none"
    email_from: str | None = None
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_use_starttls: bool = True
    # Operational kill switch: tool names listed here are refused for everyone.
    disabled_tools: Annotated[list[str], NoDecode] = []

    # HTTP
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """Accept a comma-separated string from the environment."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("llm_fallback_models", mode="before")
    @classmethod
    def _split_fallbacks(cls, value: object) -> object:
        if isinstance(value, str):
            return [name.strip() for name in value.split(",") if name.strip()]
        return value

    @field_validator("disabled_tools", mode="before")
    @classmethod
    def _split_disabled(cls, value: object) -> object:
        if isinstance(value, str):
            return [name.strip() for name in value.split(",") if name.strip()]
        return value

    @field_validator(
        "tavily_api_key", "smtp_password", "anthropic_api_key", "openrouter_api_key", mode="before"
    )
    @classmethod
    def _blank_secret_is_none(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("redis_url", "smtp_host", "smtp_username", "email_from", mode="before")
    @classmethod
    def _blank_is_none(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @model_validator(mode="after")
    def _providers_are_complete(self) -> "Settings":
        if self.llm_provider == "openrouter" and not self.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY is required when LLM_PROVIDER=openrouter.")
        if self.llm_provider == "openrouter" and not self.llm_allow_paid_models:
            paid = [
                m
                for m in [self.llm_model, *self.llm_fallback_models]
                if not (m.endswith(":free") or m == "openrouter/free")
            ]
            if paid:
                raise ValueError(
                    f"Refusing non-free OpenRouter model(s) {paid}: they can cost money. "
                    "Use a ':free' model, or set LLM_ALLOW_PAID_MODELS=true to allow it."
                )
        if self.search_provider == "tavily" and not self.tavily_api_key:
            raise ValueError("TAVILY_API_KEY is required when SEARCH_PROVIDER=tavily.")
        if self.email_provider == "smtp" and not (self.smtp_host and self.email_from):
            raise ValueError("SMTP_HOST and EMAIL_FROM are required when EMAIL_PROVIDER=smtp.")
        if self.require_email_verification and self.email_provider == "none":
            raise ValueError("REQUIRE_EMAIL_VERIFICATION=true needs EMAIL_PROVIDER=smtp.")
        return self

    @field_validator("jwt_secret_key", mode="before")
    @classmethod
    def _blank_secret_is_dev_default(cls, value: object) -> object:
        # A blank value falls back to the dev secret, which production then refuses.
        return DEV_JWT_SECRET if isinstance(value, str) and not value.strip() else value

    @model_validator(mode="after")
    def _refuse_insecure_production(self) -> "Settings":
        if self.environment == "production":
            secret = self.jwt_secret_key.get_secret_value()
            if secret == DEV_JWT_SECRET or len(secret) < 32:
                raise ValueError(
                    "JWT_SECRET_KEY must be set to a random value of at least 32 characters "
                    "in production."
                )
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
