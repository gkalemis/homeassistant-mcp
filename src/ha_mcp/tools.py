from typing import Any

from mcp.server import MCPServer

from .client import HomeAssistantClient


def register_tools(
    mcp: MCPServer,
    client: HomeAssistantClient,
) -> None:

    @mcp.tool()
    async def home_assistant_status() -> dict[str, Any]:
        """Check whether the Home Assistant REST API is reachable."""
        return await client.api_status()

    @mcp.tool()
    async def get_states() -> list[dict[str, Any]]:
        """Return the current state of every Home Assistant entity."""
        return await client.states()

    @mcp.tool()
    async def get_entity(
        entity_id: str,
    ) -> dict[str, Any]:
        """Return the state and attributes of one entity."""
        return await client.entity(entity_id)

    @mcp.tool()
    async def list_entities(
        domain: str,
    ) -> list[dict[str, Any]]:
        """
        Return all Home Assistant entities belonging to a domain.

        Examples:
        light
        switch
        sensor
        automation
        climate
        """
        states = await client.states()

        prefix = f"{domain}."

        return [
            state
            for state in states
            if state.get("entity_id", "").startswith(prefix)
        ]

    @mcp.tool()
    async def list_automations() -> list[dict[str, Any]]:
        """Return all Home Assistant automation entities."""
        states = await client.states()

        return [
            state
            for state in states
            if state.get("entity_id", "").startswith("automation.")
        ]

    @mcp.tool()
    async def list_scripts() -> list[dict[str, Any]]:
        """Return all Home Assistant script entities."""
        states = await client.states()

        return [
            state
            for state in states
            if state.get("entity_id", "").startswith("script.")
        ]

    @mcp.tool()
    async def get_config() -> dict[str, Any]:
        """Return basic Home Assistant configuration information."""
        return await client.config()


    @mcp.tool()
    async def list_services() -> list[dict[str, Any]]:
        """Return all registered Home Assistant services."""
        return await client.services()


    @mcp.tool()
    async def get_history(
        entity_id: str,
        start_time: str,
    ) -> Any:
        """
        Return state history for an entity.

        start_time must be ISO 8601, for example:
        2026-08-07T00:00:00+03:00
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

        Returns:
        - current automation state
        - last triggered time
        - execution mode
        - current active executions
        - state history
        - logbook entries

        start_time must be ISO 8601, for example:
        2026-08-07T00:00:00+03:00
        """
        return await client.automation_diagnostics(
            entity_id=entity_id,
            start_time=start_time,
        )
