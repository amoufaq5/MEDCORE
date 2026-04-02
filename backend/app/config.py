"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # App
    APP_ENV: Literal["development", "staging", "production"] = "development"
    APP_SECRET_KEY: str = "change-me-in-production"
    APP_PORT: int = 8000

    # PostgreSQL
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "medcore"
    POSTGRES_USER: str = "medcore"
    POSTGRES_PASSWORD: str = "medcore"

    # MongoDB
    MONGO_URI: str = "mongodb://localhost:27017/medcore"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # AWS HealthLake
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_REGION: str = "us-east-1"
    AWS_HEALTHLAKE_DATASTORE_ID: str = ""

    # Model
    MODEL_PATH: str = "./checkpoints/medcore-v1/merged_model"
    ROUTER_MODEL_PATH: str = "./checkpoints/router/deberta-medical"
    USE_LOCAL_MODEL: bool = False
    MODEL_INFERENCE_ENDPOINT: str = ""
    MODEL_API_KEY: str = ""

    # External APIs
    NCBI_API_KEY: str = ""
    FDA_API_KEY: str = ""
    CLINICALTRIALS_API_KEY: str = ""

    # Security
    JWT_SECRET: str = "change-me-in-production"
    JWT_EXPIRY_HOURS: int = 24
    PHI_ENCRYPTION_KEY: str = ""

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:19006"

    # RunPod
    RUNPOD_API_KEY: str = ""
    RUNPOD_POD_ID: str = ""

    # W&B
    WANDB_API_KEY: str = ""
    WANDB_PROJECT: str = "medcore-ai"

    @property
    def DATABASE_URL(self) -> str:
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def DATABASE_URL_SYNC(self) -> str:
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @field_validator("APP_ENV")
    @classmethod
    def validate_env(cls, v: str) -> str:
        if v not in ("development", "staging", "production"):
            raise ValueError("APP_ENV must be development, staging, or production")
        return v

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


@lru_cache()
def get_settings() -> Settings:
    return Settings()
