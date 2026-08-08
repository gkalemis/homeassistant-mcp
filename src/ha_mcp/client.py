import asyncio
import json
from typing import Any

import httpx
import websockets

from .config import Settings


class HomeAssistantClient:
    """Asynchronous client for the Home Assistant REST and WebSocket APIs."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def headers(self) -> dict[str, str]:
        """Return HTTP headers required by the Home Assistant REST API."""
        return {
            "Authorization": f"Bearer {self.settings.ha_token}",
            "Content-Type": "application/json",
        }

    async def get(self, path: str) -> Any:
        """Send an authenticated GET request to Home Assistant."""
        url = f"{self.settings.ha_url}{path}"

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                url,
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    async def post(
        self,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        """Send an authenticated POST request to Home Assistant."""
        url = f"{self.settings.ha_url}{path}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                url,
                headers=self.headers,
                json=payload,
            )
            response.raise_for_status()

            if not response.content:
                return None

            return response.json()

    async def api_status(self) -> dict[str, Any]:
        """Return the Home Assistant REST API status."""
        return await self.get("/api/")

    async def config(self) -> dict[str, Any]:
        """Return Home Assistant configuration information."""
        return await self.get("/api/config")

    async def services(self) -> list[dict[str, Any]]:
        """Return all registered Home Assistant services."""
        return await self.get("/api/services")

    async def states(self) -> list[dict[str, Any]]:
        """Return the current states of all Home Assistant entities."""
        return await self.get("/api/states")

    async def entity(self, entity_id: str) -> dict[str, Any]:
        """Return the state of one Home Assistant entity."""
        return await self.get(
            f"/api/states/{entity_id}"
        )

    async def history(
        self,
        entity_id: str,
        start_time: str,
    ) -> Any:
        """Return state history for an entity."""
        return await self.get(
            f"/api/history/period/{start_time}"
            f"?filter_entity_id={entity_id}"
        )

    async def logbook(
        self,
        start_time: str,
        entity_id: str | None = None,
    ) -> Any:
        """Return Home Assistant logbook entries."""
        path = f"/api/logbook/{start_time}"

        if entity_id:
            path += f"?entity={entity_id}"

        return await self.get(path)

    async def automation_diagnostics(
        self,
        entity_id: str,
        start_time: str,
    ) -> dict[str, Any]:
        """Collect read-only diagnostic information for an automation."""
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

        attributes = entity.get(
            "attributes",
            {},
        )

        return {
            "entity": entity,
            "last_triggered": attributes.get(
                "last_triggered"
            ),
            "mode": attributes.get("mode"),
            "current": attributes.get("current"),
            "history": history,
            "logbook": logbook,
        }

    async def check_configuration(
        self,
    ) -> dict[str, Any]:
        """Run Home Assistant's full configuration check."""
        result = await self.post(
            "/api/config/core/check_config"
        )

        if not isinstance(result, dict):
            raise RuntimeError(
                "Unexpected Home Assistant "
                "configuration check response"
            )

        return result

    def _websocket_url(self) -> str:
        """Build the Home Assistant WebSocket API URL."""
        url = self.settings.ha_url.rstrip("/")

        if url.startswith("https://"):
            return (
                "wss://"
                + url.removeprefix("https://")
                + "/api/websocket"
            )

        if url.startswith("http://"):
            return (
                "ws://"
                + url.removeprefix("http://")
                + "/api/websocket"
            )

        raise RuntimeError(
            "HA_URL must start with http:// or https://"
        )

    async def websocket_command(
        self,
        command: dict[str, Any],
        *,
        timeout: float = 15.0,
    ) -> Any:
        """
        Execute an authenticated Home Assistant WebSocket command.

        Supports normal result responses as well as ping/pong responses.
        A timeout prevents commands from waiting indefinitely.
        """
        websocket_url = self._websocket_url()

        async with websockets.connect(
            websocket_url,
            open_timeout=timeout,
            close_timeout=5,
        ) as websocket:
            first_raw = await asyncio.wait_for(
                websocket.recv(),
                timeout=timeout,
            )

            first_message = json.loads(first_raw)

            if (
                first_message.get("type")
                != "auth_required"
            ):
                raise RuntimeError(
                    "Unexpected Home Assistant "
                    "WebSocket authentication response: "
                    f"{first_message}"
                )

            await websocket.send(
                json.dumps(
                    {
                        "type": "auth",
                        "access_token": (
                            self.settings.ha_token
                        ),
                    }
                )
            )

            auth_raw = await asyncio.wait_for(
                websocket.recv(),
                timeout=timeout,
            )

            auth_response = json.loads(auth_raw)

            if auth_response.get("type") != "auth_ok":
                raise RuntimeError(
                    "Home Assistant WebSocket "
                    "authentication failed: "
                    f"{auth_response}"
                )

            request_id = 1

            request = {
                "id": request_id,
                **command,
            }

            await websocket.send(
                json.dumps(request)
            )

            while True:
                try:
                    raw_response = await asyncio.wait_for(
                        websocket.recv(),
                        timeout=timeout,
                    )
                except TimeoutError as exc:
                    raise RuntimeError(
                        "Timed out waiting for Home Assistant "
                        "WebSocket response"
                    ) from exc

                response = json.loads(raw_response)

                if response.get("id") != request_id:
                    continue

                response_type = response.get("type")

                if response_type == "pong":
                    return {
                        "type": "pong",
                        "id": response.get("id"),
                    }

                if response_type != "result":
                    continue

                if not response.get("success"):
                    error = response.get(
                        "error",
                        {},
                    )

                    raise RuntimeError(
                        "Home Assistant WebSocket "
                        "command failed: "
                        f"{error.get('code')}: "
                        f"{error.get('message')}"
                    )

                return response.get("result")

    async def websocket_ping(self) -> dict[str, Any]:
        """
        Verify authenticated WebSocket communication with Home Assistant.

        Home Assistant responds to a ping command with a pong message.
        """
        result = await self.websocket_command(
            {
                "type": "ping",
            }
        )

        if not isinstance(result, dict):
            raise RuntimeError(
                "Unexpected Home Assistant WebSocket ping response"
            )

        if result.get("type") != "pong":
            raise RuntimeError(
                "Home Assistant WebSocket did not return pong"
            )

        return {
            "connected": True,
            "authenticated": True,
            "pong": True,
        }
