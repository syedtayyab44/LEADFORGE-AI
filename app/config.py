from functools import lru_cache
import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    app_name: str = "LEADFORGE AI"
    app_secret: str = "development-only-change-me"
    database_url: str = "sqlite:////tmp/leadforge.db" if os.getenv("VERCEL") else "sqlite:///./leadforge.db"
    search_provider: str = "tavily"
    tavily_api_key: str = ""
    serpapi_api_key: str = ""
    search_timeout_seconds: int = 20
    ai_provider: str = "none"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-haiku-latest"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    report_recipient: str = ""
    smtp_use_tls: bool = True

@lru_cache
def get_settings() -> Settings:
    return Settings()
