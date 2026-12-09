from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# Public placeholder for local development only. The app refuses to start in production with it.
DEV_SECRET = "dev-only-insecure-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="BIRGE_", extra="ignore")

    database_url: str = "sqlite:///./birge.db"
    secret_key: str = DEV_SECRET
    environment: str = "development"
    access_token_minutes: int = 480
    cookie_secure: bool = False
    cookie_name: str = "birge_session"
    # Peers whose X-Forwarded-For header is trusted (the Next.js server that proxies /api to this API).
    # Assumes exactly one trusted proxy hop; see docs/DEPLOYMENT.md.
    trusted_proxies: str = "127.0.0.1,::1"
    # Explicit demo mode: enables the role switcher for the synthetic demo accounts. Never allowed in production.
    demo_mode: bool = False
    # AI drafting provider for specialist drafts. Empty (default) = none: drafts are assembled by fixed rules.
    # No external provider adapter ships with BIRGE; see app/ai_service.py and docs/ANALYTICS_AND_REPORTS.md.
    ai_provider: str = ""
    # Milo conversational AI (child-facing). Empty provider = off: Milo then answers only from its built-in rules and says so.
    # The key is read from the environment only (never committed, never sent to the browser). See docs/AI_SAFETY.md.
    milo_provider: str = ""  # "" or "anthropic"
    milo_api_key: str = ""
    milo_model: str = "claude-haiku-5-5"
    milo_timeout_seconds: float = 12.0
    milo_max_output_tokens: int = 300
    milo_rate_per_minute: int = 10  # per child, free-text requests
    milo_rate_per_day: int = 150  # per child
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Optional fixed date (YYYY-MM-DD) used by the seed script for reproducible demos.
    seed_reference_date: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
