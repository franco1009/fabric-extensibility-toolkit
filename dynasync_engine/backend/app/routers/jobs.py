import asyncio
from fastapi import APIRouter, Depends, HTTPException
from app.config import Settings, get_settings
from app.models.schemas import SyncJobCreate
from app.services.db import JobStore
from app.services.sync_worker import SyncWorker
from app.services.request_auth import RequestAuth, request_auth

router = APIRouter(prefix="/api/v1/sync-jobs", tags=["Sync Jobs"])


def store(settings: Settings) -> JobStore:
    return JobStore(settings.db_file)


def effective_settings(settings: Settings, auth: RequestAuth) -> Settings:
    try:
        return auth.apply_to_settings(settings)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("")
async def create_job(
    payload: SyncJobCreate,
    auth: RequestAuth = Depends(request_auth),
    settings: Settings = Depends(get_settings),
):
    st = effective_settings(settings, auth)
    s = store(st)
    worker = SyncWorker(
        st,
        s,
        dataverse_token=None if auth.is_service_principal else auth.dataverse_token,
        fabric_token=None if auth.is_service_principal else auth.fabric_token,
        storage_token=None if auth.is_service_principal else auth.storage_token,
    )
    job_id = worker.create_job(payload)
    asyncio.create_task(worker.run_initial_load(job_id))
    return {"job_id": job_id, "status": "queued", "auth": "service_principal" if auth.is_service_principal else "oauth"}


@router.get("/{job_id}")
async def get_job(job_id: str, settings: Settings = Depends(get_settings)):
    job = store(settings).get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job


@router.post("/{job_id}/delta-once")
async def run_delta_once(
    job_id: str,
    auth: RequestAuth = Depends(request_auth),
    settings: Settings = Depends(get_settings),
):
    st = effective_settings(settings, auth)
    s = store(st)
    if not s.get_job(job_id):
        raise HTTPException(404, "Job not found")
    worker = SyncWorker(
        st,
        s,
        dataverse_token=None if auth.is_service_principal else auth.dataverse_token,
        fabric_token=None if auth.is_service_principal else auth.fabric_token,
        storage_token=None if auth.is_service_principal else auth.storage_token,
    )
    asyncio.create_task(worker.run_delta_once(job_id))
    return {"job_id": job_id, "status": "delta_queued"}
