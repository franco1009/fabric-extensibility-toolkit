from __future__ import annotations

from typing import Any
import httpx

from app.config import Settings
from app.services.auth import AzureAuth
from app.services.http import raise_for_api, ExternalApiError


MOCK_ENTITIES = [
    {
        "logical_name": "account",
        "entity_set_name": "accounts",
        "display_name": "Account",
        "track_changes": True,
        "is_custom": False,
    },
    {
        "logical_name": "contact",
        "entity_set_name": "contacts",
        "display_name": "Contact",
        "track_changes": True,
        "is_custom": False,
    },
    {
        "logical_name": "opportunity",
        "entity_set_name": "opportunities",
        "display_name": "Opportunity",
        "track_changes": True,
        "is_custom": False,
    },
]


class DataverseClient:
    def __init__(self, settings: Settings, delegated_token: str | None = None):
        self.settings = settings
        self.delegated_token = delegated_token
        self.auth = AzureAuth(settings)

    def _base(self, environment_url: str) -> str:
        return environment_url.rstrip("/")

    def _headers(
        self,
        environment_url: str,
        extra: dict[str, str] | None = None,
    ) -> dict[str, str]:
        if self.settings.is_mock:
            return {}

        token = self.delegated_token or self.auth.token(
            f"{self._base(environment_url)}/.default"
        )

        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "OData-MaxVersion": "4.0",
            "OData-Version": "4.0",
        }

        if extra:
            headers.update(extra)

        return headers

    async def test_connection(self, environment_url: str) -> dict[str, Any]:
        if self.settings.is_mock:
            return {
                "ok": True,
                "mock": True,
                "userId": "00000000-0000-0000-0000-000000000000",
            }

        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.get(
                f"{self._base(environment_url)}/api/data/v9.2/WhoAmI()",
                headers=self._headers(environment_url),
            )

            raise_for_api(resp, "Could not connect to Dataverse")

            return {
                "ok": True,
                "response": resp.json(),
            }

    async def list_entities(self, environment_url: str) -> list[dict[str, Any]]:
        if self.settings.is_mock:
            return MOCK_ENTITIES

        select = "LogicalName,EntitySetName,DisplayName,ChangeTrackingEnabled,IsCustomEntity"
        url = f"{self._base(environment_url)}/api/data/v9.2/EntityDefinitions?$select={select}"

        rows: list[dict[str, Any]] = []

        async with httpx.AsyncClient(timeout=90) as client:
            while url:
                resp = await client.get(
                    url,
                    headers=self._headers(environment_url),
                )

                raise_for_api(resp, "Could not read Dataverse table metadata")

                data = resp.json()

                for e in data.get("value", []):
                    label = None

                    try:
                        localized_labels = (
                            e.get("DisplayName", {})
                            .get("LocalizedLabels", [])
                        )
                        if localized_labels:
                            label = localized_labels[0].get("Label")
                    except Exception:
                        label = None

                    if e.get("EntitySetName"):
                        rows.append(
                            {
                                "logical_name": e.get("LogicalName"),
                                "entity_set_name": e.get("EntitySetName"),
                                "display_name": label or e.get("LogicalName"),
                                "track_changes": bool(
                                    e.get("ChangeTrackingEnabled")
                                ),
                                "is_custom": bool(e.get("IsCustomEntity")),
                            }
                        )

                url = data.get("@odata.nextLink")

        return sorted(rows, key=lambda x: x["logical_name"] or "")

    async def entity_map(self, environment_url: str) -> dict[str, dict[str, Any]]:
        entities = await self.list_entities(environment_url)
        return {e["logical_name"]: e for e in entities}

    async def enable_change_tracking(
        self,
        environment_url: str,
        logical_name: str,
    ) -> None:
        entities = await self.entity_map(environment_url)
        entity = entities.get(logical_name)

        if not entity:
            raise ExternalApiError(
                f"Dataverse table not found: {logical_name}",
                404,
            )

        if not entity.get("track_changes"):
            raise ExternalApiError(
                (
                    f"Dataverse table '{logical_name}' does not have Change "
                    "Tracking enabled. Enable it in Power Apps table settings "
                    "before syncing."
                ),
                400,
                {"table": logical_name},
            )

    async def full_extract_with_delta(
        self,
        environment_url: str,
        entity_set_name: str,
        page_size: int = 5000,
    ) -> tuple[list[dict[str, Any]], str | None]:
        """
        Initial full extract with Dataverse Change Tracking enabled.

        IMPORTANT:
        Dataverse does NOT allow the $top query parameter when using
        Prefer: odata.track-changes.

        Correct approach:
        - Use Prefer: odata.track-changes, odata.maxpagesize=N
        - Follow @odata.nextLink until done
        - Store @odata.deltaLink for future incremental sync

        For the first Bronze milestone we select a stable set of important
        columns for the standard D365 tables. This avoids Fabric creating a
        sparse table with thousands of mostly-empty columns and makes validation
        simple in SQL.
        """

        if self.settings.is_mock:
            return (
                [
                    {
                        "id": "1",
                        "name": f"Sample {entity_set_name}",
                        "_mock": True,
                    }
                ],
                f"mock-delta://{entity_set_name}",
            )

        base_url = f"{self._base(environment_url)}/api/data/v9.2/{entity_set_name}"

        select_by_entity_set = {
            "accounts": [
                "accountid",
                "name",
                "telephone1",
                "address1_city",
                "modifiedon",
                "createdon",
            ],
            "contacts": [
                "contactid",
                "fullname",
                "emailaddress1",
                "telephone1",
                "modifiedon",
                "createdon",
            ],
            "opportunities": [
                "opportunityid",
                "name",
                "estimatedvalue",
                "modifiedon",
                "createdon",
            ],
        }

        selected_columns = select_by_entity_set.get(entity_set_name)
        if selected_columns:
            url = f"{base_url}?$select={','.join(selected_columns)}"
        else:
            url = base_url

        headers = self._headers(
            environment_url,
            {
                "Prefer": f"odata.track-changes, odata.maxpagesize={page_size}",
                "Consistency": "Strong",
            },
        )

        rows: list[dict[str, Any]] = []
        delta_link: str | None = None

        async with httpx.AsyncClient(timeout=120) as client:
            while url:
                resp = await client.get(url, headers=headers)

                raise_for_api(
                    resp,
                    f"Could not extract Dataverse data from {entity_set_name}",
                )

                data = resp.json()
                rows.extend(data.get("value", []))

                url = data.get("@odata.nextLink")

                if not url:
                    delta_link = data.get("@odata.deltaLink")

        return rows, delta_link

    async def delta_extract(
        self,
        environment_url: str,
        delta_link: str,
    ) -> tuple[list[dict[str, Any]], str | None]:
        if self.settings.is_mock or delta_link.startswith("mock-delta://"):
            return ([], delta_link)

        rows: list[dict[str, Any]] = []
        next_url: str | None = delta_link
        new_delta: str | None = None

        async with httpx.AsyncClient(timeout=120) as client:
            while next_url:
                resp = await client.get(
                    next_url,
                    headers=self._headers(environment_url),
                )

                raise_for_api(resp, "Could not read Dataverse delta changes")

                data = resp.json()
                rows.extend(data.get("value", []))

                next_url = data.get("@odata.nextLink")

                if not next_url:
                    new_delta = data.get("@odata.deltaLink", delta_link)

        return rows, new_delta
