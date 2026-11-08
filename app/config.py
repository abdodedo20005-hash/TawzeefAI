"""Application settings, read from environment variables / .env (never hard-code secrets)."""
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-change-me-change-me-change-me"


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

    # Embeddings
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024
    fake_embeddings: bool = True  # True = hashed bag-of-words vectors (no model download); set False for real runs

    upload_dir: str = "uploads"
    max_upload_mb: int = 5

    def check_production(self) -> None:
        if self.app_env == "production" and self.jwt_secret == DEV_SECRET:
            raise RuntimeError("JWT_SECRET must be set to a strong secret in production")


settings = Settings()
