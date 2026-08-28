import json
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest

from ha_mcp.client import (
    HomeAssistantClient,
)
from ha_mcp.config import Settings
from ha_mcp.exceptions import (
    HomeAssistantAPIError,
    HomeAssistantAuthenticationError,
)


@pytest.fixture
def settings() -> Settings:
    return Settings(
        ha_url="http://ha.local:8123",
        ha_token="test-token",
    )


@pytest.mark.asyncio
async def test_api_status(
    settings: Settings,
) -> None:
    def handler(
        request: httpx.Request,
    ) -> httpx.Response:
        assert (
            request.headers[
                "Authorization"
            ]
            == "Bearer test-token"
        )

        return httpx.Response(
            200,
            json={
                "message": (
                    "API running."
                )
            },
        )

    transport = (
        httpx.MockTransport(
            handler
        )
    )

    async with httpx.AsyncClient(
        transport=transport
    ) as http_client:
        client = HomeAssistantClient(
            settings,
            http_client=http_client,
        )

        result = (
            await client.api_status()
        )

        assert result == {
            "message": "API running."
        }


@pytest.mark.asyncio
async def test_rest_authentication_failure(
    settings: Settings,
) -> None:
    transport = (
        httpx.MockTransport(
            lambda request: (
                httpx.Response(
                    401
                )
            )
        )
    )

    async with httpx.AsyncClient(
        transport=transport
    ) as http_client:
        client = HomeAssistantClient(
            settings,
            http_client=http_client,
        )

        with pytest.raises(
            HomeAssistantAuthenticationError
        ):
            await client.api_status()


@pytest.mark.asyncio
async def test_entity_url_encoding_safe(
    settings: Settings,
) -> None:
    def handler(
        request: httpx.Request,
    ) -> httpx.Response:
        assert request.url.path == (
            "/api/states/"
            "sensor.temperature"
        )

        return httpx.Response(
            200,
            json={
                "entity_id": (
                    "sensor.temperature"
                ),
                "state": "20",
            },
        )

    transport = (
        httpx.MockTransport(
            handler
        )
    )

    async with httpx.AsyncClient(
        transport=transport
    ) as http_client:
        client = HomeAssistantClient(
            settings,
            http_client=http_client,
        )

        result = await client.entity(
            "sensor.temperature"
        )

        assert result[
            "entity_id"
        ] == "sensor.temperature"


@pytest.mark.asyncio
async def test_history_uses_query_parameters(
    settings: Settings,
) -> None:
    def handler(
        request: httpx.Request,
    ) -> httpx.Response:
        assert (
            request.url.params[
                "filter_entity_id"
            ]
            == "sensor.temperature"
        )

        assert (
            request.url.params[
                "end_time"
            ]
            == (
                "2026-08-08T11:00:00+03:00"
            )
        )

        return httpx.Response(
            200,
            json=[
                [
                    {
                        "state": "20"
                    },
                    {
                        "state": "21"
                    },
                ]
            ],
        )

    transport = (
        httpx.MockTransport(
            handler
        )
    )

    async with httpx.AsyncClient(
        transport=transport
    ) as http_client:
        client = HomeAssistantClient(
            settings,
            http_client=http_client,
        )

        result = await client.history(
            "sensor.temperature",
            "2026-08-08T10:00:00+03:00",
            end_time=(
                "2026-08-08T11:00:00+03:00"
            ),
            limit=1,
        )

        assert len(
            result[0]
        ) == 1


@pytest.mark.asyncio
async def test_check_configuration(
    settings: Settings,
) -> None:
    def handler(
        request: httpx.Request,
    ) -> httpx.Response:
        assert request.method == (
            "POST"
        )

        assert request.url.path == (
            "/api/config/core/"
            "check_config"
        )

        return httpx.Response(
            200,
            json={
                "result": "valid",
                "errors": None,
                "warnings": None,
            },
        )

    transport = (
        httpx.MockTransport(
            handler
        )
    )

    async with httpx.AsyncClient(
        transport=transport
    ) as http_client:
        client = HomeAssistantClient(
            settings,
            http_client=http_client,
        )

        result = (
            await client
            .check_configuration()
        )

        assert (
            result["result"]
            == "valid"
        )


@pytest.mark.asyncio
async def test_invalid_json(
    settings: Settings,
) -> None:
    transport = (
        httpx.MockTransport(
            lambda request: (
                httpx.Response(
                    200,
                    content=b"not-json",
                )
            )
        )
    )

    async with httpx.AsyncClient(
        transport=transport
    ) as http_client:
        client = HomeAssistantClient(
            settings,
            http_client=http_client,
        )

        with pytest.raises(
            HomeAssistantAPIError
        ):
            await client.api_status()


class FakeWebSocket:
    def __init__(
        self,
    ) -> None:
        self.messages = [
            json.dumps(
                {
                    "type": (
                        "auth_required"
                    )
                }
            ),
            json.dumps(
                {
                    "type": "auth_ok"
                }
            ),
            json.dumps(
                {
                    "id": 1,
                    "type": "pong",
                }
            ),
        ]

        self.sent: list[
            dict[str, Any]
        ] = []

    async def recv(
        self,
    ) -> str:
        return self.messages.pop(
            0
        )

    async def send(
        self,
        message: str,
    ) -> None:
        self.sent.append(
            json.loads(message)
        )


class FakeWebSocketContext:
    def __init__(
        self,
        websocket: FakeWebSocket,
    ) -> None:
        self.websocket = websocket

    async def __aenter__(
        self,
    ) -> FakeWebSocket:
        return self.websocket

    async def __aexit__(
        self,
        exc_type: Any,
        exc: Any,
        traceback: Any,
    ) -> None:
        return None


@pytest.mark.asyncio
async def test_websocket_ping(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_websocket = (
        FakeWebSocket()
    )

    def fake_connect(
        *args: Any,
        **kwargs: Any,
    ) -> FakeWebSocketContext:
        return FakeWebSocketContext(
            fake_websocket
        )

    monkeypatch.setattr(
        "ha_mcp.client."
        "websockets.connect",
        fake_connect,
    )

    client = HomeAssistantClient(
        settings
    )

    try:
        result = (
            await client
            .websocket_ping()
        )

        assert result == {
            "connected": True,
            "authenticated": True,
            "pong": True,
        }

        assert (
            fake_websocket.sent[
                0
            ]["type"]
            == "auth"
        )

        assert (
            fake_websocket.sent[
                1
            ]["type"]
            == "ping"
        )

        assert (
            fake_websocket.sent[
                1
            ]["id"]
            == 1
        )

    finally:
        await client.close()


@pytest.mark.asyncio
async def test_floor_registry_command(
    settings: Settings,
) -> None:
    client = HomeAssistantClient(settings)
    floors = [
        {
            "floor_id": "basement",
            "name": "Basement",
        }
    ]
    websocket_command = AsyncMock(
        return_value=floors
    )
    client.websocket_command = websocket_command

    try:
        assert await client.floor_registry() == floors
        websocket_command.assert_awaited_once_with(
            {
                "type": "config/floor_registry/list",
            }
        )
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_config_entries_command_is_fixed_and_read_only(
    settings: Settings,
) -> None:
    client = HomeAssistantClient(settings)
    entries = [{"entry_id": "entry_1", "domain": "tplink"}]
    websocket_command = AsyncMock(return_value=entries)
    client.websocket_command = websocket_command

    try:
        assert await client.config_entries() == entries
        websocket_command.assert_awaited_once_with(
            {"type": "config_entries/get"}
        )
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_full_entity_registry_command_is_fixed_and_read_only(
    settings: Settings,
) -> None:
    client = HomeAssistantClient(settings)
    entities = [
        {
            "entity_id": "sensor.example",
            "disabled_by": None,
        }
    ]
    websocket_command = AsyncMock(return_value=entities)
    client.websocket_command = websocket_command

    try:
        assert await client.entity_registry() == entities
        websocket_command.assert_awaited_once_with(
            {"type": "config/entity_registry/list"}
        )
    finally:
        await client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method_name", "command", "response"),
    [
        (
            "entity_registry_for_display",
            "config/entity_registry/list_for_display",
            {"entities": []},
        ),
        ("entity_registry", "config/entity_registry/list", []),
        ("device_registry", "config/device_registry/list", []),
        ("area_registry", "config/area_registry/list", []),
        ("floor_registry", "config/floor_registry/list", []),
        ("config_entries", "config_entries/get", []),
    ],
)
async def test_discovery_client_commands_are_fixed_reads(
    settings: Settings,
    method_name: str,
    command: str,
    response: Any,
) -> None:
    client = HomeAssistantClient(settings)
    websocket_command = AsyncMock(return_value=response)
    client.websocket_command = websocket_command

    try:
        await getattr(client, method_name)()
        websocket_command.assert_awaited_once_with({"type": command})
        assert all(
            token not in command
            for token in ("create", "update", "delete", "call_service")
        )
    finally:
        await client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method_name", "response"),
    [
        ("entity_registry_for_display", []),
        ("entity_registry_for_display", {}),
        ("entity_registry", {}),
        ("device_registry", {}),
        ("area_registry", {}),
        ("floor_registry", {}),
        ("config_entries", {}),
    ],
)
async def test_registry_response_shape_validation(
    settings: Settings,
    method_name: str,
    response: Any,
) -> None:
    client = HomeAssistantClient(settings)
    client.websocket_command = AsyncMock(
        return_value=response
    )

    try:
        with pytest.raises(HomeAssistantAPIError):
            await getattr(client, method_name)()
    finally:
        await client.close()
