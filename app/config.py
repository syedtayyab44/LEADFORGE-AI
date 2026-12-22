from functools import lru_cache
import os

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "LEADFORGE AI"
    app_secret: str = "development-only-change-me"
    database_url: str = "sqlite:////tmp/leadforge.db" if os.getenv("VERCEL") else "sqlite:///./leadforge.db"
    search_timeout_seconds: int = 20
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
