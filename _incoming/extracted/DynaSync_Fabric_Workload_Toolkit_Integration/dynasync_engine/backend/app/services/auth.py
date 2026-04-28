from __future__ import annotations
from azure.identity import ClientSecretCredential
from app.config import Settings


class AuthError(RuntimeError):
    pass


class AzureAuth:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._credential: ClientSecretCredential | None = None

    def credential(self) -> ClientSecretCredential:
        if not (self.settings.azure_tenant_id and self.settings.azure_client_id and self.settings.azure_client_secret):
            raise AuthError("AZURE_TENANT_ID, AZURE_CLIENT_ID and AZURE_CLIENT_SECRET are required in real mode.")
        if not self._credential:
            self._credential = ClientSecretCredential(
                tenant_id=self.settings.azure_tenant_id,
                client_id=self.settings.azure_client_id,
                client_secret=self.settings.azure_client_secret,
            )
        return self._credential

    def token(self, scope: str) -> str:
        return self.credential().get_token(scope).token
