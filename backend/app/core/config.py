from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CareerPilot AI API"
    ENVIRONMENT: str = "development"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@postgres:5432/careerpilot"
    REDIS_URL: str = "redis://redis:6379/0"

    JWT_SECRET_KEY: str = "dev-secret-change-in-production-32bytes!"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    ENCRYPTION_KEY: str = ""

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:3000/auth/callback/google"

    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: str = "*"

    SEED_ADMIN_EMAIL: str = "admin@careerpilot.ai"
    SEED_ADMIN_PASSWORD: str = "AdminPass123!"

    ADZUNA_APP_ID: str = ""
    ADZUNA_APP_KEY: str = ""
    GREENHOUSE_BOARDS: str = ""
    LEVER_COMPANIES: str = ""
    AUTHORIZED_FEED_URLS: str = ""

    S3_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = ""
    S3_BUCKET_NAME: str = "careerpilot-resumes"
    S3_REGION: str = "us-east-1"
    LOCAL_STORAGE_DIR: str = "/tmp/careerpilot-storage"


@lru_cache
def get_settings() -> Settings:
    return Settings()
