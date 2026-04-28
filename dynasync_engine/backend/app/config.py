from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ENV_FILE), env_file_encoding="utf-8", extra="ignore")

    dynasync_execution_mode: str = "mock"
    dynasync_debug_http: bool = False
    dynasync_db_path: str = "./dynasync.db"
    dynasync_onelake_mode: str = "local"
    dynasync_auto_sync_enabled: bool = False
    dynasync_sync_interval_seconds: int = 120

    azure_tenant_id: str | None = None
    azure_client_id: str | None = None
    azure_client_secret: str | None = None

    @property
    def execution_mode(self) -> str:
        return (self.dynasync_execution_mode or "mock").lower().strip()

    @property
    def is_mock(self) -> bool:
        return self.execution_mode != "real"

    @property
    def db_file(self) -> Path:
        p = Path(self.dynasync_db_path)
        if not p.is_absolute():
            p = BACKEND_DIR / p
        return p


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
