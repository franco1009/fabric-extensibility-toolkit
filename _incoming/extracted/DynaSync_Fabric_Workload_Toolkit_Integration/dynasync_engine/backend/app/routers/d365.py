from fastapi import APIRouter, Depends, HTTPException
from app.config import Settings, get_settings
from app.models.schemas import D365Connection
from app.services.dataverse import DataverseClient
from app.services.request_auth import RequestAuth, request_auth

router = APIRouter(prefix="/api/d365", tags=["Dataverse"])


def effective_settings(settings: Settings, auth: RequestAuth) -> Settings:
    try:
        return auth.apply_to_settings(settings)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/test")
async def test_connection(
    body: D365Connection,
    auth: RequestAuth = Depends(request_auth),
    settings: Settings = Depends(get_settings),
):
    st = effective_settings(settings, auth)
    token = auth.dataverse_token if not auth.is_service_principal else None
    return await DataverseClient(st, delegated_token=token).test_connection(body.environment_url)


@router.get("/entities")
async def list_entities(
    environment_url: str,
    auth: RequestAuth = Depends(request_auth),
    settings: Settings = Depends(get_settings),
):
    st = effective_settings(settings, auth)
    token = auth.dataverse_token if not auth.is_service_principal else None
    return {
        "mode": st.execution_mode,
        "is_mock": st.is_mock,
        "auth": "service_principal" if auth.is_service_principal else ("delegated_user" if token else "backend_service_principal"),
        "entities": await DataverseClient(st, delegated_token=token).list_entities(environment_url),
    }
