from typing import Any

from mcp.server import MCPServer

from .client import HomeAssistantClient
from .diagnostics import DiagnosticContext
from .exceptions import HomeAssistantValidationError
from .health import summarize_home_health as build_home_health
from .topology import ENTITY_SCOPE, TopologySnapshot
from .validation import (
    validate_domain,
    validate_entity_id,
    validate_limit,
)

def _optional_filter(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    return normalized or None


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

        topology = await TopologySnapshot.from_client(client)
        matching_area, matches = topology.find_registry_entities_by_area(
            requested_name
        )

        if matching_area is None:
            raise HomeAssistantValidationError(
                f"Home Assistant area not found: {area_name!r}"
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

        topology = await TopologySnapshot.from_client(client)
        matching_floor, floor_areas, matches = (
            topology.find_registry_entities_by_floor(requested_name)
        )

        if matching_floor is None:
            raise HomeAssistantValidationError(
                f"Home Assistant floor not found: {floor_name!r}"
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

    @mcp.tool()
    async def search_entities(
        text: str | None = None,
        domain: str | None = None,
        device: str | None = None,
        area: str | None = None,
        floor: str | None = None,
        integration: str | None = None,
        state: str | None = None,
        availability: str | None = None,
        limit: int = 200,
    ) -> dict[str, Any]:
        """Search normalized entities using optional AND-combined filters."""

        limit = validate_limit(limit)
        if domain is not None:
            domain = validate_domain(domain)
        availability = _optional_filter(availability)
        if availability not in {None, "available", "unavailable", "no_state"}:
            raise HomeAssistantValidationError(
                "Availability must be available, unavailable, or no_state"
            )
        topology = await TopologySnapshot.from_client(client)
        matches = topology.search_entities(
            text=_optional_filter(text),
            domain=domain,
            device=_optional_filter(device),
            area=_optional_filter(area),
            floor=_optional_filter(floor),
            integration=_optional_filter(integration),
            state=_optional_filter(state),
            availability=availability,
        )
        return {
            "entity_scope": ENTITY_SCOPE,
            "total_entities": len(matches),
            "returned_entities": min(len(matches), limit),
            "entities": matches[:limit],
        }

    @mcp.tool()
    async def search_devices(
        text: str | None = None,
        area: str | None = None,
        floor: str | None = None,
        integration: str | None = None,
        availability: str | None = None,
        limit: int = 200,
    ) -> dict[str, Any]:
        """Search normalized devices using optional AND-combined filters."""

        limit = validate_limit(limit)
        availability = _optional_filter(availability)
        if availability not in {None, "available", "unavailable", "no_state"}:
            raise HomeAssistantValidationError(
                "Availability must be available, unavailable, or no_state"
            )
        topology = await TopologySnapshot.from_client(client)
        matches = topology.search_devices(
            text=_optional_filter(text),
            area=_optional_filter(area),
            floor=_optional_filter(floor),
            integration=_optional_filter(integration),
            availability=availability,
        )
        return {
            "entity_scope": ENTITY_SCOPE,
            "total_devices": len(matches),
            "returned_devices": min(len(matches), limit),
            "devices": matches[:limit],
        }

    @mcp.tool()
    async def summarize_home_topology(
        limit: int = 200,
    ) -> dict[str, Any]:
        """Return a compact, bounded summary of the Home Assistant topology."""

        limit = validate_limit(limit)
        topology = await TopologySnapshot.from_client(client)
        unavailable = sum(
            entity["availability"] == "unavailable"
            for entity in topology.entities
        )
        no_state = sum(
            entity["availability"] == "no_state"
            for entity in topology.entities
        )
        domain_counts: dict[str, int] = {}
        for entity in topology.entities:
            domain_counts[entity["domain"]] = (
                domain_counts.get(entity["domain"], 0) + 1
            )
        domains = [
            {"domain": domain, "entities": count}
            for domain, count in sorted(domain_counts.items())
        ]
        floors = [
            {
                **floor,
                "areas": sum(
                    area["floor_id"] == floor["floor_id"]
                    for area in topology.areas
                ),
                "devices": sum(
                    device["floor_id"] == floor["floor_id"]
                    for device in topology.devices
                ),
                "entities": sum(
                    entity["floor_id"] == floor["floor_id"]
                    for entity in topology.entities
                ),
            }
            for floor in topology.floors
        ]
        areas = [
            {
                **area,
                "devices": sum(
                    device["area_id"] == area["area_id"]
                    for device in topology.devices
                ),
                "entities": sum(
                    entity["area_id"] == area["area_id"]
                    for entity in topology.entities
                ),
            }
            for area in topology.areas
        ]
        return {
            "entity_scope": ENTITY_SCOPE,
            "entity_counts": {
                "total": len(topology.entities),
                "available": len(topology.entities) - unavailable - no_state,
                "unavailable": unavailable,
                "no_state": no_state,
            },
            "total_floors": len(floors),
            "returned_floors": min(len(floors), limit),
            "floors": floors[:limit],
            "total_areas": len(areas),
            "returned_areas": min(len(areas), limit),
            "areas": areas[:limit],
            "total_devices": len(topology.devices),
            "returned_devices": min(len(topology.devices), limit),
            "devices": list(topology.devices[:limit]),
            "total_integrations": len(topology.integrations),
            "returned_integrations": min(len(topology.integrations), limit),
            "integrations": list(topology.integrations[:limit]),
            "total_domains": len(domains),
            "returned_domains": min(len(domains), limit),
            "domains": domains[:limit],
        }

    @mcp.tool()
    async def diagnose_entity(
        entity_id: str,
        limit: int = 50,
    ) -> dict[str, Any]:
        """Diagnose one entity using normalized read-only topology data."""

        entity_id = validate_entity_id(entity_id)
        limit = validate_limit(limit)
        diagnostics = await DiagnosticContext.from_client(client)
        return diagnostics.diagnose_entity(entity_id, limit)

    @mcp.tool()
    async def diagnose_device(
        device: str,
        limit: int = 50,
    ) -> dict[str, Any]:
        """Diagnose one device and its related entities."""

        query = device.strip()
        if not query:
            raise HomeAssistantValidationError(
                "Device lookup cannot be empty"
            )
        limit = validate_limit(limit)
        diagnostics = await DiagnosticContext.from_client(client)
        return diagnostics.diagnose_device(query, limit)

    @mcp.tool()
    async def diagnose_area(
        area: str,
        limit: int = 50,
    ) -> dict[str, Any]:
        """Diagnose one area and its related devices and entities."""

        query = area.strip()
        if not query:
            raise HomeAssistantValidationError(
                "Area lookup cannot be empty"
            )
        limit = validate_limit(limit)
        diagnostics = await DiagnosticContext.from_client(client)
        return diagnostics.diagnose_area(query, limit)

    @mcp.tool()
    async def summarize_home_health(
        area: str | None = None,
        floor: str | None = None,
        domain: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """Return a compact relationship-aware Home Assistant health summary."""

        if area is not None and not area.strip():
            raise HomeAssistantValidationError(
                "Area filter cannot be empty"
            )
        if floor is not None and not floor.strip():
            raise HomeAssistantValidationError(
                "Floor filter cannot be empty"
            )
        area = _optional_filter(area)
        floor = _optional_filter(floor)
        if domain is not None:
            domain = validate_domain(domain)
        limit = validate_limit(limit)
        diagnostics = await DiagnosticContext.from_client(client)
        return build_home_health(
            diagnostics,
            area=area,
            floor=floor,
            domain=domain,
            limit=limit,
        )
