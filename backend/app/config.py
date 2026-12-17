from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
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

    cors_origins: str = Field(default="http://localhost:5173,http://localhost:3000")
    database_url: str = Field(default="sqlite:///./retract.db")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
