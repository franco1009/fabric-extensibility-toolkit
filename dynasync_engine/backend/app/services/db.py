from __future__ import annotations
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self):
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    progress INTEGER NOT NULL,
                    current_step TEXT,
                    error TEXT,
                    payload_json TEXT NOT NULL,
                    result_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS job_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT NOT NULL,
                    data_json TEXT,
                    FOREIGN KEY(job_id) REFERENCES jobs(job_id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS checkpoints (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    environment_url TEXT NOT NULL,
                    table_logical_name TEXT NOT NULL,
                    entity_set_name TEXT NOT NULL,
                    delta_link TEXT,
                    last_sync_at TEXT,
                    last_batch_path TEXT,
                    full_load_completed INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(job_id, table_logical_name)
                )
                """
            )

    def create_job(self, job_id: str, payload: dict[str, Any]):
        now = utcnow()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO jobs(job_id,status,progress,current_step,payload_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                (job_id, "queued", 0, "Queued", json.dumps(payload), now, now),
            )

    def update_job(self, job_id: str, **kwargs):
        allowed = {"status", "progress", "current_step", "error", "result_json"}
        keys = [k for k in kwargs if k in allowed]
        if not keys:
            return
        sets = ",".join([f"{k}=?" for k in keys] + ["updated_at=?"])
        vals = [kwargs[k] for k in keys] + [utcnow(), job_id]
        with self._conn() as conn:
            conn.execute(f"UPDATE jobs SET {sets} WHERE job_id=?", vals)

    def log(self, job_id: str, level: str, message: str, data: dict[str, Any] | None = None):
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO job_logs(job_id,ts,level,message,data_json) VALUES(?,?,?,?,?)",
                (job_id, utcnow(), level, message, json.dumps(data) if data is not None else None),
            )

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            job = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if not job:
                return None
            logs = conn.execute("SELECT ts,level,message,data_json FROM job_logs WHERE job_id=? ORDER BY id", (job_id,)).fetchall()
        return {
            "job_id": job["job_id"],
            "status": job["status"],
            "progress": job["progress"],
            "current_step": job["current_step"],
            "error": job["error"],
            "payload": json.loads(job["payload_json"]),
            "result": json.loads(job["result_json"]) if job["result_json"] else None,
            "logs": [
                {
                    "ts": r["ts"],
                    "level": r["level"],
                    "message": r["message"],
                    "data": json.loads(r["data_json"]) if r["data_json"] else None,
                }
                for r in logs
            ],
        }

    def upsert_checkpoint(self, job_id: str, environment_url: str, table: str, entity_set_name: str, **kwargs):
        current = self.get_checkpoint(job_id, table)
        now = utcnow()
        if current:
            sets = []
            vals = []
            for k, v in kwargs.items():
                sets.append(f"{k}=?")
                vals.append(v)
            sets.append("last_sync_at=?")
            vals.append(now)
            vals.extend([job_id, table])
            with self._conn() as conn:
                conn.execute(f"UPDATE checkpoints SET {','.join(sets)} WHERE job_id=? AND table_logical_name=?", vals)
        else:
            data = {
                "delta_link": kwargs.get("delta_link"),
                "last_batch_path": kwargs.get("last_batch_path"),
                "full_load_completed": 1 if kwargs.get("full_load_completed") else 0,
            }
            with self._conn() as conn:
                conn.execute(
                    """
                    INSERT INTO checkpoints(job_id,environment_url,table_logical_name,entity_set_name,delta_link,last_sync_at,last_batch_path,full_load_completed)
                    VALUES(?,?,?,?,?,?,?,?)
                    """,
                    (job_id, environment_url, table, entity_set_name, data["delta_link"], now, data["last_batch_path"], data["full_load_completed"]),
                )

    def get_checkpoint(self, job_id: str, table: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            r = conn.execute("SELECT * FROM checkpoints WHERE job_id=? AND table_logical_name=?", (job_id, table)).fetchone()
        return dict(r) if r else None
