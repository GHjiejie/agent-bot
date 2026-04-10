from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "LangGraph Agent Platform Backend"
    app_env: str = "dev"
    database_url: str = "mysql+asyncmy://root:root@127.0.0.1:3306/agent_bot?charset=utf8mb4"
    api_key: str = "dev-api-key"
    available_models: list[str] = Field(
        default_factory=lambda: ["gpt-4o-mini", "agent-langgraph-v1"]
    )
    stream_chunk_size: int = 24
    stream_chunk_delay_ms: int = 0


@lru_cache
def get_settings() -> Settings:
    return Settings()
