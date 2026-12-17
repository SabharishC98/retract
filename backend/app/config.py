from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_ENV), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    hindsight_url: str = Field(default="http://localhost:8888")
    hindsight_api_key: str = Field(default="")
    hindsight_bank_id: str = Field(default="retract-prod")

    groq_api_key: str = Field(default="")
    groq_model: str = Field(default="openai/gpt-oss-120b")

    admin_key: str = Field(default="change-me-admin")
    app_key: str = Field(default="change-me-app")
    app_env: str = Field(default="development")

    cors_origins: str = Field(default="http://localhost:5173,http://localhost:3000")
    database_url: str = Field(default="sqlite:///./retract.db")
    auto_seed_demo: bool = Field(default=False)

    def validate_production_keys(self) -> None:
        if self.app_env.lower() == "production":
            if self.admin_key.startswith("change-me-") or self.app_key.startswith("change-me-"):
                raise RuntimeError(
                    "Refusing to start in production with default 'change-me-*' ADMIN_KEY or APP_KEY"
                )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
