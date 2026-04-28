from __future__ import annotations
import csv
import io
import json
from pathlib import Path
from typing import Any
from datetime import datetime, timezone

from azure.storage.filedatalake import DataLakeServiceClient

from app.config import Settings, BACKEND_DIR
from app.services.auth import AzureAuth
from app.services.user_tokens import StaticTokenCredential
from app.services.http import ExternalApiError


class OneLakeWriter:
    def __init__(self, settings: Settings, delegated_storage_token: str | None = None):
        self.settings = settings
        self.delegated_storage_token = delegated_storage_token
        self.auth = AzureAuth(settings)

    def _batch_name(self, table: str, kind: str, extension: str = "jsonl") -> str:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        return f"{ts}_{kind}.{extension}"

    def _primitive(self, value: Any) -> Any:
        if isinstance(value, (str, int, float, bool)) or value is None:
            return value
        return json.dumps(value, default=str)

    def _csv_payload(self, rows: list[dict[str, Any]]) -> str:
        # CSV Load Table API needs a stable header. For empty tables, write a minimal marker.
        normalized: list[dict[str, Any]] = []
        keys: list[str] = []
        seen: set[str] = set()
        for row in rows:
            flat = {k.replace("@", "odata_").replace(".", "_"): self._primitive(v) for k, v in row.items()}
            normalized.append(flat)
            for k in flat.keys():
                if k not in seen:
                    seen.add(k)
                    keys.append(k)
        if not keys:
            keys = ["dynasync_empty_marker"]
            normalized = [{"dynasync_empty_marker": "no rows returned"}]
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=keys, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(normalized)
        return buf.getvalue()

    def _credential(self):
        if self.delegated_storage_token:
            return StaticTokenCredential(self.delegated_storage_token)
        return self.auth.credential()

    async def write_csv_batch(
        self,
        workspace_id: str,
        workspace_name: str | None,
        lakehouse_name: str,
        lakehouse_id: str,
        table: str,
        kind: str,
        rows: list[dict[str, Any]],
    ) -> dict[str, str]:
        filename = self._batch_name(table, kind, "csv")
        relative_path = f"Files/dynasync/landing/{table}/{kind}/{filename}"
        payload = self._csv_payload(rows)

        if self.settings.dynasync_onelake_mode.lower() != "onelake" or self.settings.is_mock:
            root = BACKEND_DIR / ".local_onelake" / workspace_id / lakehouse_name
            target = root / relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(payload, encoding="utf-8")
            return {"path": str(target), "relative_path": relative_path, "mode": "local"}

        if not self.delegated_storage_token and not self.settings.azure_client_secret:
            raise ExternalApiError(
                "OneLake upload needs either delegated Storage token from the signed-in user or backend service principal credentials.",
                401,
            )

        credential = self._credential()
        service = DataLakeServiceClient(account_url="https://onelake.dfs.fabric.microsoft.com", credential=credential)
        file_system_name = workspace_name or workspace_id
        file_system = service.get_file_system_client(file_system=file_system_name)
        path_in_workspace = f"{lakehouse_name}.Lakehouse/{relative_path}"
        file_client = file_system.get_file_client(path_in_workspace)
        try:
            file_client.create_file()
        except Exception:
            try:
                file_client.delete_file()
            except Exception:
                pass
            file_client.create_file()
        data = payload.encode("utf-8")
        file_client.append_data(data=data, offset=0, length=len(data))
        file_client.flush_data(len(data))
        return {
            "path": f"abfss://{file_system_name}@onelake.dfs.fabric.microsoft.com/{path_in_workspace}",
            "relative_path": relative_path,
            "mode": "onelake",
        }

    async def write_jsonl_batch(
        self,
        workspace_id: str,
        lakehouse_name: str,
        lakehouse_id: str,
        table: str,
        kind: str,
        rows: list[dict[str, Any]],
    ) -> str:
        filename = self._batch_name(table, kind, "jsonl")
        relative_path = f"Files/dynasync/landing/{table}/{kind}/{filename}"
        payload = "".join(json.dumps(r, default=str) + "\n" for r in rows)
        root = BACKEND_DIR / ".local_onelake" / workspace_id / lakehouse_name
        target = root / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(payload, encoding="utf-8")
        return str(target)

    async def write_checkpoint(self, workspace_id: str, lakehouse_name: str, lakehouse_id: str, table: str, delta_link: str | None) -> str:
        data = {"table": table, "delta_link": delta_link, "saved_at": datetime.now(timezone.utc).isoformat()}
        return await self.write_jsonl_batch(workspace_id, lakehouse_name, lakehouse_id, table, "checkpoint", [data])
