from typing import Any

from mcp.server import MCPServer

from .client import HomeAssistantClient
from .validation import (
    validate_domain,
    validate_limit,
)


def register_tools(
    mcp: MCPServer,
    client: HomeAssistantClient,
) -> None:
    """Register read-only Home Assistant MCP tools."""

    @mcp.tool()
    async def home_assistant_status(
    ) -> dict[str, Any]:
        """Check REST API connectivity."""

        return await client.api_status()

    @mcp.tool()
    async def home_assistant_websocket_status(
    ) -> dict[str, bool]:
        """Check authenticated WebSocket connectivity."""

        return await client.websocket_ping()

    @mcp.tool()
    async def get_config(
    ) -> dict[str, Any]:
        """Return Home Assistant configuration metadata."""

        return await client.config()

    @mcp.tool()
    async def check_configuration(
    ) -> dict[str, Any]:
        """
        Validate Home Assistant configuration.

        This operation does not modify Home Assistant.
        """

        return await client.check_configuration()

    @mcp.tool()
    async def list_services(
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        """
        Return registered Home Assistant services.

        Results are bounded to protect MCP context.
        """

        limit = validate_limit(limit)

        services = await client.services()

        return services[:limit]

    @mcp.tool()
    async def get_states(
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        """
        Return Home Assistant entity states.

        Results are bounded to protect MCP context.
        """

        return await client.states(
            limit=limit
        )

    @mcp.tool()
    async def get_entity(
        entity_id: str,
    ) -> dict[str, Any]:
        """Return one entity and its attributes."""

        return await client.entity(
            entity_id
        )

    @mcp.tool()
    async def list_entities(
        domain: str,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        """
        Return entities belonging to a domain.

        The complete Home Assistant state list is filtered
        before the requested result limit is applied.
        """

        domain = validate_domain(
            domain
        )

        limit = validate_limit(
            limit
        )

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
        """
        Return Home Assistant automation entities.

        The complete state list is filtered before
        applying the result limit.
        """

        limit = validate_limit(
            limit
        )

        states = await client.states(
            limit=None
        )

        automations = [
            state
            for state in states
            if state.get(
                "entity_id",
                "",
            ).startswith(
                "automation."
            )
        ]

        return automations[:limit]

    @mcp.tool()
    async def list_scripts(
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        """
        Return Home Assistant script entities.

        The complete state list is filtered before
        applying the result limit.
        """

        limit = validate_limit(
            limit
        )

        states = await client.states(
            limit=None
        )

        scripts = [
            state
            for state in states
            if state.get(
                "entity_id",
                "",
            ).startswith(
                "script."
            )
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
        """
        Return bounded state history.

        start_time and end_time use ISO-8601 format.
        """

        return await client.history(
            entity_id,
            start_time,
            end_time=end_time,
            limit=limit,
            minimal_response=(
                minimal_response
            ),
        )

    @mcp.tool()
    async def get_logbook(
        start_time: str,
        entity_id: str | None = None,
        end_time: str | None = None,
        limit: int = 100,
    ) -> list[Any]:
        """
        Return bounded Home Assistant logbook entries.

        start_time and end_time use ISO-8601 format.
        """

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
        """
        Collect read-only automation diagnostics.

        Returns the automation's current state,
        last-triggered time, mode, active count,
        history and logbook information.
        """

        return (
            await client.automation_diagnostics(
                entity_id,
                start_time,
                end_time=end_time,
                limit=limit,
            )
        )
