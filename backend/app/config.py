from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ReviewIQ Results API"
    debug: bool = True
    database_url: str = "sqlite:///./reviewiq.db"

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql://", 1)
        return value

    redis_url: str = "redis://localhost:6379/0"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # SaaS
    saas_mode: bool = False
    session_secret: str = "change-me-in-production"
    session_cookie_name: str = "reviewiq_session"
    frontend_url: str = "http://localhost:5173"
    backend_url: str = "http://127.0.0.1:8001"

    # LLM
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str = ""
    llm_api_base: str = ""
    llm_api_version: str = "2024-02-15-preview"

    # GitHub (legacy PAT + webhook)
    github_webhook_secret: str = ""
    github_token: str = ""
    github_api_base: str = "https://api.github.com"

    # GitHub App + OAuth (SaaS)
    github_app_id: str = ""
    github_app_slug: str = "reviewiq"
    github_app_private_key: str = ""
    github_app_webhook_secret: str = ""
    github_oauth_client_id: str = ""
    github_oauth_client_secret: str = ""

    # Stripe (Phase 2)
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_id_pro: str = ""

    risk_threshold: int = 70
    worker_poll_interval: float = 1.0
    free_plan_monthly_analyses: int = 100

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        if self.frontend_url and self.frontend_url not in origins:
            origins.append(self.frontend_url.rstrip("/"))
        return origins

    @property
    def effective_github_webhook_secret(self) -> str:
        return self.github_app_webhook_secret or self.github_webhook_secret

    @property
    def github_install_url(self) -> str:
        return f"https://github.com/apps/{self.github_app_slug}/installations/new"


settings = Settings()
