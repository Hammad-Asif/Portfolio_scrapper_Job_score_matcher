from pydantic_settings import BaseSettings
from typing import Optional, List
import os


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "AI Content API"
    DEBUG: bool = False
    ENVIRONMENT: str = "production"  # "development", "staging", "production"
    
    # Security
    SECRET_KEY: str = os.environ.get("SECRET_KEY", "")
    ALLOWED_HOSTS: List[str] = ["localhost", "127.0.0.1"]
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8000"]
    API_KEY: Optional[str] = None  # For API authentication
    
    # Database
    DATABASE_URL: str = "sqlite:///./content_api.db"
    
    # LLM/OpenRouter
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = ""
    OPENROUTER_API_KEY: Optional[str] = None
    OPENROUTER_AI_MODEL: str = "qwen/qwen3.6-plus:free"
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 30
    RATE_LIMIT_SCRAPER_PER_HOUR: int = 10
    
    # Request Timeouts
    REQUEST_TIMEOUT_SECONDS: int = 120
    LLM_REQUEST_TIMEOUT: int = 120
    
    # Scraping
    SCRAPE_TIMEOUT_SECONDS: int = 120
    MAX_SCRAPE_URL_LENGTH: int = 2048
    ALLOWED_SCRAPING_DOMAINS: Optional[List[str]] = None  # None = allow all, set specific domains for allowlist
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"  # "json" or "text"
    
    # Sentry/Error Monitoring
    SENTRY_DSN: Optional[str] = None
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()

# Validate critical settings in production
if settings.ENVIRONMENT == "production":
    if not settings.SECRET_KEY:
        raise ValueError(
            "SECRET_KEY must be set in production. "
            "Generate one with: python -c 'import secrets; print(secrets.token_urlsafe(32))'"
        )
    if settings.DEBUG:
        raise ValueError("DEBUG must be False in production")