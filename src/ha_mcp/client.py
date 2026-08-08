import asyncio
import itertools
import json
from typing import Any

import httpx
import websockets

from .config import Settings
from .exceptions import (
    HomeAssistantAPIError,
    HomeAssistantAuthenticationError,
    HomeAssistantConnectionError,
    HomeAssistantValidationError,
)
from .validation import (
    validate_entity_id,
    validate_iso8601,
    validate_limit,
)


class HomeAssistantClient:
    """
    Asynchronous Home Assistant REST and WebSocket client.

    The HTTP client is reused for the lifetime of this object
    so connections can be pooled efficiently.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings

        self._owns_http_client = (
            http_client is None
        )

        self._http_client = (
            http_client
            or httpx.AsyncClient(
                timeout=httpx.Timeout(
                    30.0,
                    connect=10.0,
                )
            )
        )

        self._websocket_ids = (
            itertools.count(1)
        )

    @property
    def headers(
        self,
    ) -> dict[str, str]:
        """Return REST API authentication headers."""

        return {
            "Authorization": (
                f"Bearer {self.settings.ha_token}"
            ),
            "Content-Type": (
                "application/json"
            ),
        }

    async def close(self) -> None:
        """Close owned network resources."""

        if self._owns_http_client:
            await self._http_client.aclose()

    async def __aenter__(
        self,
    ) -> "HomeAssistantClient":
        return self

    async def __aexit__(
        self,
        exc_type: Any,
        exc: Any,
        traceback: Any,
    ) -> None:
        await self.close()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        """Execute an authenticated REST request."""

        url = (
            f"{self.settings.ha_url}"
            f"{path}"
        )

        try:
            response = (
                await self._http_client.request(
                    method,
                    url,
                    headers=self.headers,
                    params=params,
                    json=payload,
                )
            )

        except httpx.TimeoutException as exc:
            raise HomeAssistantConnectionError(
                "Timed out while communicating "
                "with Home Assistant"
            ) from exc

        except httpx.RequestError as exc:
            raise HomeAssistantConnectionError(
                "Unable to communicate with "
                "Home Assistant"
            ) from exc

        if response.status_code in {
            401,
            403,
        }:
            raise (
                HomeAssistantAuthenticationError(
                    "Home Assistant REST "
                    "authentication failed"
                )
            )

        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise HomeAssistantAPIError(
                "Home Assistant REST API "
                f"returned HTTP "
                f"{response.status_code}"
            ) from exc

        if not response.content:
            return None

        try:
            return response.json()
        except ValueError as exc:
            raise HomeAssistantAPIError(
                "Home Assistant returned "
                "invalid JSON"
            ) from exc

    async def get(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> Any:
        """Send an authenticated GET request."""

        return await self._request(
            "GET",
            path,
            params=params,
        )

    async def post(
        self,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        """Send an authenticated POST request."""

        return await self._request(
            "POST",
            path,
            payload=payload,
        )

    async def api_status(
        self,
    ) -> dict[str, Any]:
        """Return REST API status."""

        result = await self.get(
            "/api/"
        )

        if not isinstance(
            result,
            dict,
        ):
            raise HomeAssistantAPIError(
                "Unexpected Home Assistant "
                "status response"
            )

        return result

    async def config(
        self,
    ) -> dict[str, Any]:
        """Return Home Assistant configuration metadata."""

        result = await self.get(
            "/api/config"
        )

        if not isinstance(
            result,
            dict,
        ):
            raise HomeAssistantAPIError(
                "Unexpected Home Assistant "
                "configuration response"
            )

        return result

    async def services(
        self,
    ) -> list[dict[str, Any]]:
        """Return registered Home Assistant services."""

        result = await self.get(
            "/api/services"
        )

        if not isinstance(
            result,
            list,
        ):
            raise HomeAssistantAPIError(
                "Unexpected Home Assistant "
                "services response"
            )

        return result

    async def states(
        self,
        *,
        limit: int | None = 500,
    ) -> list[dict[str, Any]]:
        """
        Return current Home Assistant entity states.

        If limit is None, return the complete list.
        A numeric limit is validated and applied after retrieval.
        """

        if limit is not None:
            limit = validate_limit(
                limit
            )

        result = await self.get(
            "/api/states"
        )

        if not isinstance(
            result,
            list,
        ):
            raise HomeAssistantAPIError(
                "Unexpected Home Assistant "
                "states response"
            )

        if limit is None:
            return result

        return result[:limit]

    async def entity(
        self,
        entity_id: str,
    ) -> dict[str, Any]:
        """Return one Home Assistant entity."""

        entity_id = (
            validate_entity_id(
                entity_id
            )
        )

        result = await self.get(
            f"/api/states/{entity_id}"
        )

        if not isinstance(
            result,
            dict,
        ):
            raise HomeAssistantAPIError(
                "Unexpected Home Assistant "
                "entity response"
            )

        return result

    async def history(
        self,
        entity_id: str,
        start_time: str,
        *,
        end_time: str | None = None,
        limit: int = 100,
        minimal_response: bool = True,
    ) -> list[Any]:
        """Return bounded state history for an entity."""

        entity_id = (
            validate_entity_id(
                entity_id
            )
        )

        start_time = (
            validate_iso8601(
                start_time
            )
        )

        limit = validate_limit(
            limit
        )

        params: dict[str, Any] = {
            "filter_entity_id": (
                entity_id
            ),
        }

        if end_time is not None:
            params["end_time"] = (
                validate_iso8601(
                    end_time
                )
            )

        if minimal_response:
            params[
                "minimal_response"
            ] = ""

        result = await self.get(
            (
                "/api/history/period/"
                f"{start_time}"
            ),
            params=params,
        )

        if not isinstance(
            result,
            list,
        ):
            raise HomeAssistantAPIError(
                "Unexpected Home Assistant "
                "history response"
            )

        if (
            result
            and isinstance(
                result[0],
                list,
            )
        ):
            return [
                history[:limit]
                for history in result
            ]

        return result[:limit]

    async def logbook(
        self,
        start_time: str,
        entity_id: str | None = None,
        *,
        end_time: str | None = None,
        limit: int = 100,
    ) -> list[Any]:
        """Return bounded Home Assistant logbook entries."""

        start_time = (
            validate_iso8601(
                start_time
            )
        )

        limit = validate_limit(
            limit
        )

        params: dict[str, Any] = {}

        if entity_id is not None:
            params["entity"] = (
                validate_entity_id(
                    entity_id
                )
            )

        if end_time is not None:
            params["end_time"] = (
                validate_iso8601(
                    end_time
                )
            )

        result = await self.get(
            f"/api/logbook/{start_time}",
            params=params,
        )

        if not isinstance(
            result,
            list,
        ):
            raise HomeAssistantAPIError(
                "Unexpected Home Assistant "
                "logbook response"
            )

        return result[:limit]

    async def automation_diagnostics(
        self,
        entity_id: str,
        start_time: str,
        *,
        end_time: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        """Collect read-only automation diagnostics."""

        entity_id = (
            validate_entity_id(
                entity_id
            )
        )

        if not entity_id.startswith(
            "automation."
        ):
            raise HomeAssistantValidationError(
                "entity_id must belong to "
                "the automation domain"
            )

        (
            entity,
            history,
            logbook,
        ) = await asyncio.gather(
            self.entity(
                entity_id
            ),
            self.history(
                entity_id,
                start_time,
                end_time=end_time,
                limit=limit,
            ),
            self.logbook(
                start_time,
                entity_id,
                end_time=end_time,
                limit=limit,
            ),
        )

        attributes = entity.get(
            "attributes",
            {},
        )

        return {
            "entity": entity,
            "last_triggered": (
                attributes.get(
                    "last_triggered"
                )
            ),
            "mode": (
                attributes.get(
                    "mode"
                )
            ),
            "current": (
                attributes.get(
                    "current"
                )
            ),
            "history": history,
            "logbook": logbook,
        }

    async def check_configuration(
        self,
    ) -> dict[str, Any]:
        """Run Home Assistant's configuration check."""

        result = await self.post(
            "/api/config/core/check_config"
        )

        if not isinstance(
            result,
            dict,
        ):
            raise HomeAssistantAPIError(
                "Unexpected Home Assistant "
                "configuration check response"
            )

        return result

    def _websocket_url(
        self,
    ) -> str:
        """Build the Home Assistant WebSocket URL."""

        url = (
            self.settings.ha_url
            .rstrip("/")
        )

        if url.startswith(
            "https://"
        ):
            return (
                "wss://"
                + url.removeprefix(
                    "https://"
                )
                + "/api/websocket"
            )

        if url.startswith(
            "http://"
        ):
            return (
                "ws://"
                + url.removeprefix(
                    "http://"
                )
                + "/api/websocket"
            )

        raise HomeAssistantConnectionError(
            "HA_URL must start with "
            "http:// or https://"
        )

    async def websocket_command(
        self,
        command: dict[str, Any],
        *,
        timeout: float = 15.0,
    ) -> Any:
        """
        Execute one authenticated WebSocket command.

        The timeout applies to the entire operation.
        """

        websocket_url = (
            self._websocket_url()
        )

        request_id = next(
            self._websocket_ids
        )

        command_without_id = {
            key: value
            for key, value
            in command.items()
            if key != "id"
        }

        request = {
            **command_without_id,
            "id": request_id,
        }

        try:
            async with asyncio.timeout(
                timeout
            ):
                async with (
                    websockets.connect(
                        websocket_url,
                        open_timeout=timeout,
                        close_timeout=5,
                    )
                    as websocket
                ):
                    first_message = (
                        json.loads(
                            await websocket.recv()
                        )
                    )

                    if (
                        first_message.get(
                            "type"
                        )
                        != "auth_required"
                    ):
                        raise HomeAssistantAPIError(
                            "Unexpected Home Assistant "
                            "WebSocket authentication "
                            "response"
                        )

                    await websocket.send(
                        json.dumps(
                            {
                                "type": "auth",
                                "access_token": (
                                    self.settings
                                    .ha_token
                                ),
                            }
                        )
                    )

                    auth_response = (
                        json.loads(
                            await websocket.recv()
                        )
                    )

                    auth_type = (
                        auth_response.get(
                            "type"
                        )
                    )

                    if (
                        auth_type
                        == "auth_invalid"
                    ):
                        raise (
                            HomeAssistantAuthenticationError(
                                "Home Assistant WebSocket "
                                "authentication failed"
                            )
                        )

                    if (
                        auth_type
                        != "auth_ok"
                    ):
                        raise HomeAssistantAPIError(
                            "Unexpected Home Assistant "
                            "WebSocket authentication "
                            "response"
                        )

                    await websocket.send(
                        json.dumps(
                            request
                        )
                    )

                    while True:
                        response = (
                            json.loads(
                                await websocket.recv()
                            )
                        )

                        if (
                            response.get(
                                "id"
                            )
                            != request_id
                        ):
                            continue

                        response_type = (
                            response.get(
                                "type"
                            )
                        )

                        if (
                            response_type
                            == "pong"
                        ):
                            return {
                                "type": "pong",
                                "id": request_id,
                            }

                        if (
                            response_type
                            != "result"
                        ):
                            continue

                        if not response.get(
                            "success"
                        ):
                            error = (
                                response.get(
                                    "error",
                                    {},
                                )
                            )

                            raise HomeAssistantAPIError(
                                "Home Assistant WebSocket "
                                "command failed: "
                                f"{error.get('code')}: "
                                f"{error.get('message')}"
                            )

                        return response.get(
                            "result"
                        )

        except TimeoutError as exc:
            raise HomeAssistantConnectionError(
                "Timed out while waiting for "
                "Home Assistant WebSocket"
            ) from exc

        except (
            OSError,
            websockets.WebSocketException,
        ) as exc:
            raise HomeAssistantConnectionError(
                "Unable to communicate with "
                "Home Assistant WebSocket"
            ) from exc

    async def websocket_ping(
        self,
    ) -> dict[str, bool]:
        """Verify authenticated WebSocket connectivity."""

        result = await self.websocket_command(
            {
                "type": "ping",
            }
        )

        if not isinstance(
            result,
            dict,
        ):
            raise HomeAssistantAPIError(
                "Unexpected Home Assistant "
                "WebSocket ping response"
            )

        if result.get(
            "type"
        ) != "pong":
            raise HomeAssistantAPIError(
                "Home Assistant WebSocket "
                "did not return pong"
            )

        return {
            "connected": True,
            "authenticated": True,
            "pong": True,
        }
