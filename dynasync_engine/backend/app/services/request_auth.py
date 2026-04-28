from __future__ import annotations
from dataclasses import dataclass

from fastapi import Header

from app.config import Settings


@dataclass
class RequestAuth:
    auth_mode: str | None = None
    dataverse_token: str | None = None
    fabric_token: str | None = None
    storage_token: str | None = None
    tenant_id: str | None = None
    client_id: str | None = None
    client_secret: str | None = None

    @property
    def is_service_principal(self) -> bool:
        return (self.auth_mode or "").lower() == "service_principal"

    @property
    def is_oauth(self) -> bool:
        return (self.auth_mode or "").lower() == "oauth" or bool(self.dataverse_token or self.fabric_token or self.storage_token)

    def apply_to_settings(self, settings: Settings) -> Settings:
        """Return a settings instance that uses per-request service principal credentials when provided."""
        if self.is_service_principal:
            missing = []
            if not self.tenant_id:
                missing.append("Tenant ID")
            if not self.client_id:
                missing.append("Client ID")
            if not self.client_secret:
                missing.append("Client Secret")
            if missing:
                raise ValueError("Service Principal auth missing: " + ", ".join(missing))
            return settings.model_copy(
                update={
                    "dynasync_execution_mode": "real",
                    "azure_tenant_id": self.tenant_id,
                    "azure_client_id": self.client_id,
                    "azure_client_secret": self.client_secret,
                }
            )
        return settings


def request_auth(
    x_auth_mode: str | None = Header(default=None, alias="X-Auth-Mode"),
    x_dataverse_token: str | None = Header(default=None, alias="X-Dataverse-Token"),
    x_fabric_token: str | None = Header(default=None, alias="X-Fabric-Token"),
    x_storage_token: str | None = Header(default=None, alias="X-Storage-Token"),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-Id"),
    x_client_id: str | None = Header(default=None, alias="X-Client-Id"),
    x_client_secret: str | None = Header(default=None, alias="X-Client-Secret"),
) -> RequestAuth:
    return RequestAuth(
        auth_mode=x_auth_mode,
        dataverse_token=x_dataverse_token,
        fabric_token=x_fabric_token,
        storage_token=x_storage_token,
        tenant_id=x_tenant_id,
        client_id=x_client_id,
        client_secret=x_client_secret,
    )
