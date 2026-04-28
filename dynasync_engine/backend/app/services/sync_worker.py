from __future__ import annotations

import asyncio
import json
from typing import Any
from uuid import uuid4

from app.config import Settings
from app.models.schemas import SyncJobCreate
from app.services.dataverse import DataverseClient
from app.services.db import JobStore
from app.services.fabric import FabricClient
from app.services.http import ExternalApiError
from app.services.onelake import OneLakeWriter


class SyncWorker:
    def __init__(
        self,
        settings: Settings,
        store: JobStore,
        dataverse_token: str | None = None,
        fabric_token: str | None = None,
        storage_token: str | None = None,
    ):
        self.settings = settings
        self.store = store
        self.dataverse = DataverseClient(settings, delegated_token=dataverse_token)
        self.fabric = FabricClient(settings, delegated_token=fabric_token)
        self.writer = OneLakeWriter(settings, delegated_storage_token=storage_token)

    def create_job(self, payload: SyncJobCreate) -> str:
        job_id = str(uuid4())
        self.store.create_job(job_id, payload.model_dump())
        return job_id

    def _log(self, job_id: str, level: str, message: str, data: dict[str, Any] | None = None):
        self.store.log(job_id, level, message, data)

    def _progress(self, job_id: str, progress: int, step: str):
        self.store.update_job(job_id, status="running", progress=progress, current_step=step)
        self._log(job_id, "INFO", step)

    async def run_initial_load(self, job_id: str):
        job = self.store.get_job(job_id)
        if not job:
            return

        payload = SyncJobCreate(**job["payload"])

        try:
            self._progress(job_id, 5, "Validate Dataverse connection")
            await self.dataverse.test_connection(payload.environment_url)

            self._progress(job_id, 10, "Read Dataverse metadata")
            entity_map = await self.dataverse.entity_map(payload.environment_url)

            selected = []
            for table_name in payload.tables:
                if table_name not in entity_map:
                    raise ExternalApiError(
                        f"Selected table not found in Dataverse metadata: {table_name}",
                        404,
                    )
                selected.append(entity_map[table_name])

            self._progress(job_id, 18, "Validate Change Tracking")
            for entity in selected:
                await self.dataverse.enable_change_tracking(
                    payload.environment_url,
                    entity["logical_name"],
                )

            self._progress(job_id, 28, "Create or reuse Bronze Lakehouse")
            bronze = await self.fabric.create_or_get_lakehouse(
                payload.workspace_id,
                payload.bronze_lakehouse_name,
            )

            silver = None
            gold = None

            if payload.create_silver_lakehouse:
                self._progress(job_id, 34, "Create or reuse Silver Lakehouse")
                silver = await self.fabric.create_or_get_lakehouse(
                    payload.workspace_id,
                    payload.silver_lakehouse_name,
                )

            if payload.create_gold_lakehouse:
                self._progress(job_id, 40, "Create or reuse Gold Lakehouse")
                gold = await self.fabric.create_or_get_lakehouse(
                    payload.workspace_id,
                    payload.gold_lakehouse_name,
                )

            results: dict[str, Any] = {
                "bronze": bronze,
                "silver": silver,
                "gold": gold,
                "tables": {},
            }

            total = max(1, len(selected))

            for index, entity in enumerate(selected):
                table = entity["logical_name"]
                entity_set = entity["entity_set_name"]
                base_progress = 45 + int((index / total) * 40)

                self._progress(job_id, base_progress, f"Initial load: {table}")

                rows, delta_link = await self.dataverse.full_extract_with_delta(
                    payload.environment_url,
                    entity_set,
                    page_size=payload.batch_page_size,
                )

                self._log(
                    job_id,
                    "INFO",
                    f"Rows extracted for {table}",
                    {
                        "table": table,
                        "entity_set": entity_set,
                        "row_count": len(rows),
                        "sample": rows[:1] if rows else [],
                    },
                )

                batch = await self.writer.write_csv_batch(
                    workspace_id=payload.workspace_id,
                    workspace_name=payload.workspace_name,
                    lakehouse_name=payload.bronze_lakehouse_name,
                    lakehouse_id=bronze["id"],
                    table=table,
                    kind="full",
                    rows=rows,
                )

                batch_path = batch["path"]

                table_load = None

                if batch.get("mode") == "onelake":
                    table_load = await self.fabric.load_table_from_csv_file(
                        workspace_id=payload.workspace_id,
                        lakehouse_id=bronze["id"],
                        table_name=table,
                        relative_path=batch["relative_path"],
                        mode="Overwrite",
                    )
                    self._log(job_id, "INFO", f"Created/loaded Bronze table {table}", table_load)
                else:
                    self._log(
                        job_id,
                        "WARN",
                        f"Local mode: wrote CSV batch for {table}, but did not create a Fabric table",
                        batch,
                    )

                checkpoint_path = await self.writer.write_checkpoint(
                    payload.workspace_id,
                    payload.bronze_lakehouse_name,
                    bronze["id"],
                    table,
                    delta_link,
                )

                self.store.upsert_checkpoint(
                    job_id=job_id,
                    environment_url=payload.environment_url,
                    table=table,
                    entity_set_name=entity_set,
                    delta_link=delta_link,
                    last_batch_path=batch_path,
                    full_load_completed=True,
                )

                results["tables"][table] = {
                    "entity_set_name": entity_set,
                    "rows_written": len(rows),
                    "batch_path": batch_path,
                    "checkpoint_path": checkpoint_path,
                    "table_load": table_load,
                    "has_delta_link": bool(delta_link),
                }

                self._log(job_id, "INFO", f"Wrote initial batch for {table}", results["tables"][table])

            self._progress(job_id, 92, "Initial load completed")

            if payload.polling_enabled:
                self.store.update_job(
                    job_id,
                    status="running",
                    progress=100,
                    current_step="Initial load completed. Polling for changes.",
                    result_json=json.dumps(results),
                )

                self._log(
                    job_id,
                    "INFO",
                    "Polling enabled. Starting continuous delta polling.",
                    {"poll_interval_seconds": payload.poll_interval_seconds or 60},
                )

                while True:
                    await asyncio.sleep(payload.poll_interval_seconds or 60)

                    current_job = self.store.get_job(job_id)
                    if current_job and current_job.get("status") in ["cancelled", "failed"]:
                        self._log(job_id, "INFO", "Stopping polling because job is no longer active.")
                        break

                    self._log(job_id, "INFO", "Running scheduled delta sync.")
                    await self.run_delta_once(job_id, update_job=False)
            else:
                self.store.update_job(
                    job_id,
                    status="completed",
                    progress=100,
                    current_step="Completed",
                    result_json=json.dumps(results),
                )

                self._log(job_id, "INFO", "DynaSync CDC job completed", results)

        except ExternalApiError as error:
            self.store.update_job(
                job_id,
                status="failed",
                error=error.message,
                result_json=json.dumps(
                    {
                        "error": error.data,
                        "status_code": error.status_code,
                    }
                ),
            )
            self._log(
                job_id,
                "ERROR",
                error.message,
                {
                    "status_code": error.status_code,
                    "data": error.data,
                },
            )

        except Exception as error:
            self.store.update_job(job_id, status="failed", error=str(error))
            self._log(
                job_id,
                "ERROR",
                str(error),
                {
                    "type": type(error).__name__,
                },
            )

    async def run_delta_once(self, job_id: str, update_job: bool = True):
        job = self.store.get_job(job_id)
        if not job:
            return

        payload = SyncJobCreate(**job["payload"])

        bronze = (job.get("result") or {}).get("bronze") or {
            "id": f"mock-{payload.bronze_lakehouse_name}"
        }

        if update_job:
            self.store.update_job(
                job_id,
                status="running",
                current_step="Delta sync",
                progress=50,
            )

        for table in payload.tables:
            checkpoint = self.store.get_checkpoint(job_id, table)

            if not checkpoint or not checkpoint.get("delta_link"):
                self._log(job_id, "WARN", f"Skipping delta for {table}: no checkpoint/delta link")
                continue

            rows, new_delta_link = await self.dataverse.delta_extract(
                payload.environment_url,
                checkpoint["delta_link"],
            )

            if rows:
                batch = await self.writer.write_csv_batch(
                    workspace_id=payload.workspace_id,
                    workspace_name=payload.workspace_name,
                    lakehouse_name=payload.bronze_lakehouse_name,
                    lakehouse_id=bronze["id"],
                    table=table,
                    kind="incremental",
                    rows=rows,
                )

                self.store.upsert_checkpoint(
                    job_id=job_id,
                    environment_url=payload.environment_url,
                    table=table,
                    entity_set_name=checkpoint["entity_set_name"],
                    delta_link=new_delta_link,
                    last_batch_path=batch["path"],
                    full_load_completed=True,
                )

                self._log(
                    job_id,
                    "INFO",
                    f"Wrote incremental CSV batch for {table}",
                    {
                        "rows": len(rows),
                        **batch,
                    },
                )
            else:
                self.store.upsert_checkpoint(
                    job_id=job_id,
                    environment_url=payload.environment_url,
                    table=table,
                    entity_set_name=checkpoint["entity_set_name"],
                    delta_link=new_delta_link,
                    full_load_completed=True,
                )

                self._log(job_id, "INFO", f"No changes for {table}")

        if update_job:
            self.store.update_job(
                job_id,
                status="completed",
                current_step="Delta sync completed",
                progress=100,
            )