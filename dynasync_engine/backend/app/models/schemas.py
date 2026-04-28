from pydantic import BaseModel, Field, HttpUrl
from typing import Literal, Any


class D365Connection(BaseModel):
    environment_url: str = Field(..., examples=["https://org.crm.dynamics.com"])


class EntityInfo(BaseModel):
    logical_name: str
    entity_set_name: str
    display_name: str | None = None
    track_changes: bool = False
    is_custom: bool = False


class FabricWorkspace(BaseModel):
    id: str
    display_name: str


class LakehouseConfig(BaseModel):
    bronze_lakehouse_name: str = "bronze_d365"
    create_silver_lakehouse: bool = False
    silver_lakehouse_name: str = "silver_d365"
    create_gold_lakehouse: bool = False
    gold_lakehouse_name: str = "gold_d365"


class SyncJobCreate(BaseModel):
    environment_url: str
    tables: list[str]
    workspace_id: str
    workspace_name: str | None = None
    bronze_lakehouse_name: str = "bronze_d365"
    create_silver_lakehouse: bool = False
    silver_lakehouse_name: str = "silver_d365"
    create_gold_lakehouse: bool = False
    gold_lakehouse_name: str = "gold_d365"
    polling_enabled: bool = False
    poll_interval_seconds: int = 120
    batch_page_size: int = 5000


class JobLog(BaseModel):
    ts: str
    level: Literal["INFO", "WARN", "ERROR", "DEBUG"]
    message: str
    data: dict[str, Any] | None = None


class SyncJobStatus(BaseModel):
    job_id: str
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    progress: int
    current_step: str | None = None
    error: str | None = None
    payload: dict[str, Any]
    result: dict[str, Any] | None = None
    logs: list[JobLog] = []
