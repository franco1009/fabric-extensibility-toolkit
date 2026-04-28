from __future__ import annotations
from typing import Any
import httpx


class ExternalApiError(RuntimeError):
    def __init__(self, message: str, status_code: int | None = None, data: Any | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.data = data


def json_or_text(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except Exception:
        return resp.text


def raise_for_api(resp: httpx.Response, message: str):
    if resp.status_code >= 400:
        raise ExternalApiError(f"{message} · HTTP {resp.status_code}", resp.status_code, json_or_text(resp))
