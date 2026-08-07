from typing import Any

import httpx

from .config import Settings


class HomeAssistantClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.ha_token}",
            "Content-Type": "application/json",
        }

    async def get(self, path: str) -> Any:
        url = f"{self.settings.ha_url}{path}"

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                url,
                headers=self.headers,
            )

            response.raise_for_status()

            return response.json()

    async def api_status(self) -> dict[str, Any]:
        return await self.get("/api/")

    async def states(self) -> list[dict[str, Any]]:
        return await self.get("/api/states")

    async def entity(self, entity_id: str) -> dict[str, Any]:
        return await self.get(
            f"/api/states/{entity_id}"
        )

    async def config(self) -> dict[str, Any]:
        return await self.get("/api/config")

    async def services(self) -> list[dict[str, Any]]:
        return await self.get("/api/services")

    async def history(
        self,
        entity_id: str,
        start_time: str,
    ) -> Any:
        return await self.get(
            f"/api/history/period/{start_time}"
            f"?filter_entity_id={entity_id}"
        )

    async def logbook(
        self,
        start_time: str,
        entity_id: str | None = None,
    ) -> Any:
        path = f"/api/logbook/{start_time}"

        if entity_id:
            path += f"?entity={entity_id}"

        return await self.get(path)

    async def automation_diagnostics(
        self,
        entity_id: str,
        start_time: str,
    ) -> dict[str, Any]:
        if not entity_id.startswith("automation."):
            raise ValueError(
                "entity_id must belong to the automation domain"
            )

        entity = await self.entity(entity_id)
        history = await self.history(
            entity_id=entity_id,
            start_time=start_time,
        )
        logbook = await self.logbook(
            start_time=start_time,
            entity_id=entity_id,
        )

        return {
            "entity": entity,
            "last_triggered": entity.get(
                "attributes", {}
            ).get("last_triggered"),
            "mode": entity.get(
                "attributes", {}
            ).get("mode"),
            "current": entity.get(
                "attributes", {}
            ).get("current"),
            "history": history,
            "logbook": logbook,
        }
