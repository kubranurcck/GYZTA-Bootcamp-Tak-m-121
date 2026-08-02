from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SupplierIQ"
    app_env: str = "development"
    database_url: str = "postgresql+psycopg://supplieriq:supplieriq@localhost:5432/supplieriq"
    upload_directory: Path = Path("uploads")
    max_upload_size_mb: int = Field(default=10, gt=0)
    frontend_directory: Path = Path(__file__).resolve().parents[3] / "frontend"
    auth_secret_key: str = "change-this-local-development-secret"
    access_token_expire_minutes: int = Field(default=60, gt=0)
    initial_admin_email: str = "merve.t@company.com"
    initial_admin_password: str = "supplieriq2026"
    initial_admin_name: str = "Merve T."
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.6-flash"
    gemini_api_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_timeout_seconds: float = Field(default=12.0, gt=0)
    anthropic_api_key: str | None = None
    claude_api_key: str | None = None
    claude_model: str = "claude-haiku-4-5-20251001"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def active_ai_api_key(self) -> str | None:
        return self.anthropic_api_key or self.claude_api_key or self.gemini_api_key

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
