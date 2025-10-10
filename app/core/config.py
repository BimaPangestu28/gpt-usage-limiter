"""
Application configuration.

Loads configuration from environment variables.
"""
import os
from typing import Literal

from dotenv import load_dotenv
from pydantic_settings import BaseSettings

# Load environment variables
load_dotenv()


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # API Configuration
    app_name: str = "GPT Usage Limiter"
    app_version: str = "1.0.0"
    debug: bool = False

    # Server Configuration
    host: str = "0.0.0.0"
    port: int = 8000

    # OpenAI Configuration
    openai_api_base_url: str = "https://api.openai.com"
    openai_api_key: str = ""  # Real OpenAI API key untuk forward requests

    # Storage Configuration
    storage_type: Literal["sqlite", "memory", "redis"] = "sqlite"
    sqlite_db_path: str = "usage_data.db"
    redis_url: str = "redis://localhost:6379"

    # Rate Limit Configuration
    rate_limit_requests_per_minute: int = 60
    rate_limit_tokens_per_minute: int = 90000
    rate_limit_requests_per_day: int = 1000
    rate_limit_tokens_per_day: int = 2000000

    # Authentication Configuration
    admin_username: str = "admin"
    admin_password: str = "changeme"
    session_secret_key: str = "your-secret-key-change-in-production"
    session_expire_minutes: int = 60

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }


# Global settings instance
settings = Settings()
