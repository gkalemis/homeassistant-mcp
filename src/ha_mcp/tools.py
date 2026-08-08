from typing import Any

from mcp.server import MCPServer

from .client import HomeAssistantClient


def register_tools(
    mcp: MCPServer,
    client: HomeAssistantClient,
) -> None:
    """Register Home Assistant tools with the MCP server."""

    @mcp.tool()
    async def home_assistant_status() -> dict[str, Any]:
        """
        Check whether the Home Assistant REST API is reachable.
        """
        return await client.api_status()

    @mcp.tool()
    async def home_assistant_websocket_status() -> dict[str, Any]:
        """
        Check authenticated Home Assistant WebSocket connectivity.

        This operation is read-only.
        """
        return await client.websocket_ping()

    @mcp.tool()
    async def get_config() -> dict[str, Any]:
        """
        Return Home Assistant configuration information.
        """
        return await client.config()

    @mcp.tool()
    async def check_configuration() -> dict[str, Any]:
        """
        Run Home Assistant's configuration.yaml validation.

        This checks the configuration but does not modify it.
        """
        return await client.check_configuration()

    @mcp.tool()
    async def list_services() -> list[dict[str, Any]]:
        """
        Return all registered Home Assistant services.

        Listing services does not execute them.
        """
        return await client.services()

    @mcp.tool()
    async def get_states() -> list[dict[str, Any]]:
        """
        Return the current state of every Home Assistant entity.
        """
        return await client.states()

    @mcp.tool()
    async def get_entity(
        entity_id: str,
    ) -> dict[str, Any]:
        """
        Return the current state and attributes of one entity.
        """
        return await client.entity(entity_id)

    @mcp.tool()
    async def list_entities(
        domain: str,
    ) -> list[dict[str, Any]]:
        """
        Return entities belonging to a Home Assistant domain.

        Examples:
        light
        switch
        sensor
        binary_sensor
        climate
        automation
        script
        """
        states = await client.states()

        prefix = f"{domain}."

        return [
            state
            for state in states
            if state.get(
                "entity_id",
                "",
            ).startswith(prefix)
        ]

    @mcp.tool()
    async def list_automations() -> list[dict[str, Any]]:
        """
        Return all Home Assistant automation entities.
        """
        states = await client.states()

        return [
            state
            for state in states
            if state.get(
                "entity_id",
                "",
            ).startswith("automation.")
        ]

    @mcp.tool()
    async def list_scripts() -> list[dict[str, Any]]:
        """
        Return all Home Assistant script entities.
        """
        states = await client.states()

        return [
            state
            for state in states
            if state.get(
                "entity_id",
                "",
            ).startswith("script.")
        ]

    @mcp.tool()
    async def get_history(
        entity_id: str,
        start_time: str,
    ) -> Any:
        """
        Return state history for an entity.

        start_time must be ISO 8601.

        Example:
        2026-08-08T00:00:00+03:00
        """
        return await client.history(
            entity_id=entity_id,
            start_time=start_time,
        )

    @mcp.tool()
    async def get_logbook(
        start_time: str,
        entity_id: str | None = None,
    ) -> Any:
        """
        Return Home Assistant logbook entries.

        start_time must be ISO 8601.
        entity_id is optional.
        """
        return await client.logbook(
            start_time=start_time,
            entity_id=entity_id,
        )

    @mcp.tool()
    async def diagnose_automation(
        entity_id: str,
        start_time: str,
    ) -> dict[str, Any]:
        """
        Collect diagnostic information about a Home Assistant automation.

        Returns current state, last-triggered time, execution mode,
        active execution count, state history and logbook entries.

        This tool does not modify the automation.
        """
        return await client.automation_diagnostics(
            entity_id=entity_id,
            start_time=start_time,
        )
