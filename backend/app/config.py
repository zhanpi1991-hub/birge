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
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Optional fixed date (YYYY-MM-DD) used by the seed script for reproducible demos.
    seed_reference_date: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
