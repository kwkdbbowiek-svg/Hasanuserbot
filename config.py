import os
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator


class Settings(BaseSettings):
    # ── Bot ──────────────────────────────────────────────────
    bot_token: str = Field(..., alias="BOT_TOKEN")
    admin_id: int = Field(..., alias="ADMIN_ID")

    # ── Database ──────────────────────────────────────────────
    database_url: str = Field(..., alias="DATABASE_URL")

    # ── Monitoring ────────────────────────────────────────────
    check_interval_seconds: int = Field(default=60, alias="CHECK_INTERVAL_SECONDS")

    # ── HTTP ──────────────────────────────────────────────────
    request_timeout: int = Field(default=15, alias="REQUEST_TIMEOUT")
    max_concurrent_requests: int = Field(default=50, alias="MAX_CONCURRENT_REQUESTS")

    # ── To'lov ────────────────────────────────────────────────
    admin_card: str = Field(default="8600 0000 0000 0000", alias="ADMIN_CARD")

    @field_validator("database_url", mode="before")
    @classmethod
    def fix_database_url(cls, v: str) -> str:
        """
        Railway postgresql:// ni postgresql+asyncpg:// ga o'zgartiradi.
        SQLAlchemy async driver uchun zarur.
        """
        if v.startswith("postgres://"):
            v = v.replace("postgres://", "postgresql+asyncpg://", 1)
        elif v.startswith("postgresql://") and "+asyncpg" not in v:
            v = v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    model_config = {
        # .env fayl bo'lmasa ham xatolik bermasin (Railway env vars ishlatadi)
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "populate_by_name": True,
        "extra": "ignore",
    }


settings = Settings()
