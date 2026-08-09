import asyncio
from typing import Any

from mcp.server import MCPServer

from .client import HomeAssistantClient
from .exceptions import HomeAssistantValidationError
from .validation import (
    validate_domain,
    validate_limit,
)


def _resolve_effective_area(
    entity: dict[str, Any],
    device_areas: dict[str, str | None],
) -> tuple[str | None, str | None]:
    """Resolve an entity's direct or device-inherited area."""

    entity_area_id = entity.get("ai")

    if entity_area_id:
        return str(entity_area_id), "entity"

    device_id = entity.get("di")
    device_area_id = device_areas.get(device_id)

    if device_area_id:
        return device_area_id, "device"

    return None, None


def register_tools(
    mcp: MCPServer,
    client: HomeAssistantClient,
) -> None:
    """Register read-only Home Assistant MCP tools."""

    @mcp.tool()
    async def home_assistant_status() -> dict[str, Any]:
        """Check REST API connectivity."""
        return await client.api_status()

    @mcp.tool()
    async def home_assistant_websocket_status() -> dict[str, bool]:
        """Check authenticated WebSocket connectivity."""
        return await client.websocket_ping()

    @mcp.tool()
    async def get_config() -> dict[str, Any]:
        """Return Home Assistant configuration metadata."""
        return await client.config()

    @mcp.tool()
    async def check_configuration() -> dict[str, Any]:
        """
        Validate Home Assistant configuration.

        This operation does not modify Home Assistant.
        """
        return await client.check_configuration()

    @mcp.tool()
    async def list_services(
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        limit = validate_limit(limit)
        services = await client.services()
        return services[:limit]

    @mcp.tool()
    async def get_states(
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        return await client.states(
            limit=limit
        )

    @mcp.tool()
    async def get_entity(
        entity_id: str,
    ) -> dict[str, Any]:
        return await client.entity(
            entity_id
        )

    @mcp.tool()
    async def list_entities(
        domain: str,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        domain = validate_domain(domain)
        limit = validate_limit(limit)

        states = await client.states(
            limit=None
        )

        prefix = f"{domain}."

        matching = [
            state
            for state in states
            if state.get(
                "entity_id",
                "",
            ).startswith(prefix)
        ]

        return matching[:limit]

    @mcp.tool()
    async def list_automations(
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        limit = validate_limit(limit)

        states = await client.states(
            limit=None
        )

        automations = [
            state
            for state in states
            if state.get(
                "entity_id",
                "",
            ).startswith("automation.")
        ]

        return automations[:limit]

    @mcp.tool()
    async def list_scripts(
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        limit = validate_limit(limit)

        states = await client.states(
            limit=None
        )

        scripts = [
            state
            for state in states
            if state.get(
                "entity_id",
                "",
            ).startswith("script.")
        ]

        return scripts[:limit]

    @mcp.tool()
    async def get_history(
        entity_id: str,
        start_time: str,
        end_time: str | None = None,
        limit: int = 100,
        minimal_response: bool = True,
    ) -> list[Any]:
        return await client.history(
            entity_id,
            start_time,
            end_time=end_time,
            limit=limit,
            minimal_response=minimal_response,
        )

    @mcp.tool()
    async def get_logbook(
        start_time: str,
        entity_id: str | None = None,
        end_time: str | None = None,
        limit: int = 100,
    ) -> list[Any]:
        return await client.logbook(
            start_time,
            entity_id,
            end_time=end_time,
            limit=limit,
        )

    @mcp.tool()
    async def diagnose_automation(
        entity_id: str,
        start_time: str,
        end_time: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        return await client.automation_diagnostics(
            entity_id,
            start_time,
            end_time=end_time,
            limit=limit,
        )

    @mcp.tool()
    async def get_entity_registry(
        limit: int = 200,
    ) -> dict[str, Any]:
        """
        Return Home Assistant's lightweight entity registry.
        """

        limit = validate_limit(limit)

        registry = await client.entity_registry_for_display()
        entities = registry.get("entities", [])

        return {
            "entity_categories": registry.get(
                "entity_categories",
                {},
            ),
            "entities": entities[:limit],
            "total_entities": len(entities),
            "returned_entities": min(
                len(entities),
                limit,
            ),
        }

    @mcp.tool()
    async def get_device_registry(
        limit: int = 200,
    ) -> dict[str, Any]:
        """
        Return registered Home Assistant devices.

        This is read-only.
        """

        limit = validate_limit(limit)

        devices = await client.device_registry()

        return {
            "devices": devices[:limit],
            "total_devices": len(devices),
            "returned_devices": min(
                len(devices),
                limit,
            ),
        }

    @mcp.tool()
    async def get_area_registry(
        limit: int = 200,
    ) -> dict[str, Any]:
        """
        Return registered Home Assistant areas.

        This is read-only.
        """

        limit = validate_limit(limit)

        areas = await client.area_registry()

        return {
            "areas": areas[:limit],
            "total_areas": len(areas),
            "returned_areas": min(
                len(areas),
                limit,
            ),
        }

    @mcp.tool()
    async def get_floor_registry(
        limit: int = 200,
    ) -> dict[str, Any]:
        """
        Return registered Home Assistant floors.

        This is read-only.
        """

        limit = validate_limit(limit)

        floors = await client.floor_registry()

        return {
            "floors": floors[:limit],
            "total_floors": len(floors),
            "returned_floors": min(
                len(floors),
                limit,
            ),
        }

    @mcp.tool()
    async def find_entities_by_area(
        area_name: str,
        limit: int = 200,
    ) -> dict[str, Any]:
        """
        Find entities assigned to an area.

        An entity is included when:
        - it is directly assigned to the area, or
        - it has no entity-level area and its device is assigned
          to the area.

        Area-name matching is case-insensitive.
        """

        limit = validate_limit(limit)

        requested_name = area_name.strip()

        if not requested_name:
            raise HomeAssistantValidationError(
                "Area name cannot be empty"
            )

        entity_registry, devices, areas = await asyncio.gather(
            client.entity_registry_for_display(),
            client.device_registry(),
            client.area_registry(),
        )

        matching_area = next(
            (
                area
                for area in areas
                if str(
                    area.get("name", "")
                ).casefold()
                == requested_name.casefold()
            ),
            None,
        )

        if matching_area is None:
            raise HomeAssistantValidationError(
                f"Home Assistant area not found: {area_name!r}"
            )

        area_id = matching_area.get("area_id")

        device_areas = {
            device["id"]: device.get("area_id")
            for device in devices
            if device.get("id") is not None
        }

        matches: list[dict[str, Any]] = []

        for entity in entity_registry.get(
            "entities",
            [],
        ):
            resolved_area_id, area_source = (
                _resolve_effective_area(
                    entity,
                    device_areas,
                )
            )

            if resolved_area_id == area_id:
                matches.append(
                    {
                        **entity,
                        "resolved_area_id": area_id,
                        "area_source": area_source,
                    }
                )

        return {
            "area": matching_area,
            "total_entities": len(matches),
            "returned_entities": min(
                len(matches),
                limit,
            ),
            "entities": matches[:limit],
        }

    @mcp.tool()
    async def find_entities_by_floor(
        floor_name: str,
        limit: int = 200,
    ) -> dict[str, Any]:
        """
        Find entities assigned to areas on a floor.

        Direct entity area assignments take precedence over
        areas inherited from devices. Floor-name matching is
        case-insensitive.
        """

        limit = validate_limit(limit)

        requested_name = floor_name.strip()

        if not requested_name:
            raise HomeAssistantValidationError(
                "Floor name cannot be empty"
            )

        entity_registry, devices, areas, floors = (
            await asyncio.gather(
                client.entity_registry_for_display(),
                client.device_registry(),
                client.area_registry(),
                client.floor_registry(),
            )
        )

        matching_floor = next(
            (
                floor
                for floor in floors
                if str(
                    floor.get("name", "")
                ).casefold()
                == requested_name.casefold()
            ),
            None,
        )

        if matching_floor is None:
            raise HomeAssistantValidationError(
                f"Home Assistant floor not found: {floor_name!r}"
            )

        floor_id = matching_floor.get("floor_id")
        floor_areas = [
            area
            for area in areas
            if area.get("floor_id") == floor_id
        ]
        floor_area_ids = {
            area["area_id"]
            for area in floor_areas
            if area.get("area_id") is not None
        }
        device_areas = {
            device["id"]: device.get("area_id")
            for device in devices
            if device.get("id") is not None
        }

        matches: list[dict[str, Any]] = []

        for entity in entity_registry.get(
            "entities",
            [],
        ):
            resolved_area_id, area_source = (
                _resolve_effective_area(
                    entity,
                    device_areas,
                )
            )

            if resolved_area_id in floor_area_ids:
                matches.append(
                    {
                        **entity,
                        "resolved_area_id": resolved_area_id,
                        "area_source": area_source,
                        "resolved_floor_id": floor_id,
                    }
                )

        return {
            "floor": matching_floor,
            "areas": floor_areas[:limit],
            "total_areas": len(floor_areas),
            "returned_areas": min(
                len(floor_areas),
                limit,
            ),
            "total_entities": len(matches),
            "returned_entities": min(
                len(matches),
                limit,
            ),
            "entities": matches[:limit],
        }
