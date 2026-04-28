from __future__ import annotations
from typing import Any
import asyncio
import httpx
from app.config import Settings
from app.services.auth import AzureAuth
from app.services.http import raise_for_api, ExternalApiError


class FabricClient:
    def __init__(self, settings: Settings, delegated_token: str | None = None):
        self.settings = settings
        self.delegated_token = delegated_token
        self.auth = AzureAuth(settings)
        self.base_url = "https://api.fabric.microsoft.com/v1"

    def _headers(self) -> dict[str, str]:
        token = self.delegated_token or self.auth.token("https://api.fabric.microsoft.com/.default")
        return {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json"}

    async def list_workspaces(self) -> list[dict[str, Any]]:
        if self.settings.is_mock:
            return [{"id": "mock-workspace-id", "display_name": "Mock Fabric Workspace"}]
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.get(f"{self.base_url}/workspaces", headers=self._headers())
            raise_for_api(resp, "Could not list Fabric workspaces")
            data = resp.json().get("value", [])
        return [{"id": x.get("id"), "display_name": x.get("displayName") or x.get("display_name") or x.get("name")} for x in data]

    async def list_items(self, workspace_id: str, item_type: str | None = None) -> list[dict[str, Any]]:
        if self.settings.is_mock:
            return []
        url = f"{self.base_url}/workspaces/{workspace_id}/items"
        if item_type:
            url += f"?type={item_type}"
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.get(url, headers=self._headers())
            raise_for_api(resp, "Could not list Fabric workspace items")
            return resp.json().get("value", [])

    async def create_or_get_lakehouse(self, workspace_id: str, display_name: str) -> dict[str, Any]:
        if self.settings.is_mock:
            return {"id": f"mock-{display_name}", "displayName": display_name, "type": "Lakehouse", "_mock": True}
        items = await self.list_items(workspace_id, "Lakehouse")
        for item in items:
            if (item.get("displayName") or item.get("name")) == display_name:
                item["_reused"] = True
                return item
        body = {"displayName": display_name}
        async with httpx.AsyncClient(timeout=90) as client:
            resp = await client.post(f"{self.base_url}/workspaces/{workspace_id}/lakehouses", headers=self._headers(), json=body)
            raise_for_api(resp, f"Could not create Fabric Lakehouse {display_name}")
            return resp.json()

    async def load_table_from_csv_file(
        self,
        workspace_id: str,
        lakehouse_id: str,
        table_name: str,
        relative_path: str,
        mode: str = "Overwrite",
    ) -> dict[str, Any]:
        """Preview Fabric Lakehouse Load Table API: load CSV file under Files/ into a managed table."""
        if self.settings.is_mock:
            return {"_mock": True, "table": table_name, "relativePath": relative_path}
        url = f"{self.base_url}/workspaces/{workspace_id}/lakehouses/{lakehouse_id}/tables/{table_name}/load"
        body = {
            "relativePath": relative_path,
            "pathType": "File",
            "mode": mode,
            "recursive": False,
            "formatOptions": {"format": "Csv", "header": True, "delimiter": ","},
        }
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, headers=self._headers(), json=body)
            if resp.status_code == 202:
                operation_url = resp.headers.get("Location")
                operation_id = resp.headers.get("x-ms-operation-id")
                if operation_url:
                    for _ in range(60):
                        await asyncio.sleep(5)
                        op = await client.get(operation_url, headers=self._headers())
                        if op.status_code >= 400:
                            raise_for_api(op, f"Could not poll Lakehouse table load for {table_name}")
                        data = op.json() if op.text else {}
                        status = (data.get("status") or data.get("operationStatus") or "").lower()
                        if status in {"succeeded", "completed"}:
                            return {"operation_id": operation_id, "status": "Succeeded", "relativePath": relative_path}
                        if status in {"failed", "cancelled", "canceled"}:
                            raise ExternalApiError(f"Lakehouse table load failed for {table_name}", 400, data)
                    return {"operation_id": operation_id, "status": "Accepted", "relativePath": relative_path, "note": "operation still running"}
                return {"status": "Accepted", "relativePath": relative_path}
            raise_for_api(resp, f"Could not start Lakehouse table load for {table_name}")
            return resp.json()
