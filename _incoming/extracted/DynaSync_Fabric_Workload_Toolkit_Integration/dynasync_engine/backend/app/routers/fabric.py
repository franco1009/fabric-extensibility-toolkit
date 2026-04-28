from fastapi import APIRouter, Depends, HTTPException
from app.config import Settings, get_settings
from app.services.fabric import FabricClient
from app.services.request_auth import RequestAuth, request_auth

router = APIRouter(prefix="/api/fabric", tags=["Fabric"])


def effective_settings(settings: Settings, auth: RequestAuth) -> Settings:
    try:
        return auth.apply_to_settings(settings)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/workspaces")
async def list_workspaces(
    auth: RequestAuth = Depends(request_auth),
    settings: Settings = Depends(get_settings),
):
    st = effective_settings(settings, auth)
    token = auth.fabric_token if not auth.is_service_principal else None
    return {
        "mode": st.execution_mode,
        "is_mock": st.is_mock,
        "auth": "service_principal" if auth.is_service_principal else ("delegated_user" if token else "backend_service_principal"),
        "workspaces": await FabricClient(st, delegated_token=token).list_workspaces(),
    }
