"""Application settings, read from environment variables / .env (never hard-code secrets)."""
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"  # dev | test | production
    database_url: str = "sqlite:///./dev.db"
    jwt_secret: str = DEV_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    bcrypt_rounds: int = 12
    seed_password: str = "ChangeMe123!"

    # LLM: fake (default, no key needed) | anthropic | openai
    llm_provider: str = "fake"
    llm_model: str = ""
    llm_api_key: str = ""
    llm_timeout_s: int = 60
    llm_cache_dir: str = ""  # set to a folder to cache LLM answers on disk (cheaper, reproducible evaluations)
    llm_base_url: str = ""  # only for OpenAI-compatible providers (e.g. Gemini: https://generativelanguage.googleapis.com/v1beta/openai/)
    llm_temperature: str = "0"  # a number, or empty / "default" to use the provider's default
    llm_max_calls: int = 0  # safety cap on LLM calls per process (0 = unlimited): protects your budget from loops
    llm_max_retries: int = 2  # short waits on per-minute rate limits before giving up / failing over
    llm_reasoning_effort: str = "low"  # sent to OpenAI-compatible providers; dropped automatically if unsupported
    # FREE setup: an ordered chain of presets, first = primary. Example: LLM_PROVIDERS=groq,gemini
    llm_providers: str = ""
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    openrouter_api_key: str = ""
    openrouter_model: str = ""  # free model ids change often: copy one ending in ":free" from openrouter.ai/models
    # Optional single fallback used automatically when the primary provider fails (rate limit, outage, no credit)
    llm_fallback_provider: str = ""
    llm_fallback_model: str = ""
    llm_fallback_api_key: str = ""
    llm_fallback_base_url: str = ""
    gmail_user: str = ""
    gmail_app_password: str = ""
    gmail_smtp_host: str = "smtp.gmail.com"
    gmail_smtp_port: int = 587

    # Embeddings
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024
    fake_embeddings: bool = True  # True = hashed bag-of-words vectors (no model download); set False for real runs

    upload_dir: str = "uploads"
    max_upload_mb: int = 5

    @property
    def temperature(self) -> float | None:
        t = self.llm_temperature.strip().lower()
        return None if t in ("", "default", "none") else float(t)

    def check_production(self) -> None:
        if self.app_env == "production" and self.jwt_secret == DEV_SECRET:
            raise RuntimeError("JWT_SECRET must be set to a strong secret in production")


settings = Settings()
