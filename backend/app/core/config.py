from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    project_name: str = "GrocerOS"
    environment: str = "local"
    # Nothing configured logging at all, so the root logger kept its default
    # of WARNING and every logger.info in the backend was discarded. That is
    # how an order alert could be accepted by Meta, reported undelivered, and
    # leave no trace of either in production.
    log_level: str = "INFO"
    secret_key: str = Field(default="change-this-in-production")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480
    database_url: str = "postgresql+asyncpg://groceros:groceros@localhost:5432/groceros"
    backend_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Additional origins allowed to call the public storefront API (comma list).
    storefront_cors_origins: str = ""

    # GCS
    gcs_bucket_name: str = ""
    gcs_credentials_file: str = ""

    # Platform-level WhatsApp kill switch
    whatsapp_platform_enabled: bool = Field(default=False)

    # Store local timezone used for WhatsApp store-hours checks (IANA name).
    store_timezone: str = "Asia/Kolkata"

    # Meta integration (app-level credentials; catalog/token live per-store in DB)
    meta_app_id: str = ""
    meta_app_secret: str = ""

    # Send order alerts as Meta-approved templates rather than free-form text.
    # Off by default: a template only works once approved, and the names and
    # parameter order here must match what was approved exactly. Flipping this
    # off reverts to free-form instantly, which is the rollback.
    whatsapp_use_templates: bool = Field(default=False)

    # Payment gateway kill switch. Off by default so a half-configured deploy
    # cannot start taking money; per-store keys live in store_payment_configs.
    payments_platform_enabled: bool = Field(default=False)
    # Public origin of this API, used to tell the gateway where to send
    # webhooks. Must be the externally reachable host, not localhost.
    public_api_base_url: str = ""

    @field_validator("backend_cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> str:
        if isinstance(value, list):
            return ",".join(value)
        return str(value)

    @field_validator("storefront_cors_origins", mode="before")
    @classmethod
    def parse_storefront_cors_origins(cls, value: Any) -> str:
        if isinstance(value, list):
            return ",".join(value)
        return str(value)

    def cors_origins_list(self) -> list[str]:
        origins = self.backend_cors_origins.split(",") + self.storefront_cors_origins.split(",")
        return [origin.strip() for origin in origins if origin.strip()]

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
