from __future__ import annotations
import time
from azure.core.credentials import AccessToken


class StaticTokenCredential:
    """Small TokenCredential wrapper for delegated user tokens sent by the frontend.

    This is for local/product-prototype use. In production, replace this with an
    On-Behalf-Of token cache in the backend.
    """

    def __init__(self, token: str, expires_in_seconds: int = 3300):
        self.token = token
        self.expires_on = int(time.time()) + expires_in_seconds

    def get_token(self, *scopes: str, **kwargs) -> AccessToken:
        return AccessToken(self.token, self.expires_on)
