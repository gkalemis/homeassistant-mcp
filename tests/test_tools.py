from typing import Any

import pytest

from ha_mcp.tools import register_tools


class FakeMCP:
    def __init__(self) -> None:
        self.tools: dict[str, Any] = {}

    def tool(self):
        def decorator(func):
            self.tools[func.__name__] = func
            return func

        return decorator


class FakeClient:
    def __init__(self) -> None:
        self._states: list[dict[str, Any]] = []

        for index in range(600):
            self._states.append(
                {
                    "entity_id": f"sensor.test_{index}",
                    "state": str(index),
                }
            )

        self._states.extend(
            [
                {
                    "entity_id": "automation.after_500",
                    "state": "on",
                },
                {
                    "entity_id": "script.after_500",
                    "state": "off",
                },
                {
                    "entity_id": "switch.after_500",
                    "state": "on",
                },
            ]
        )

    async def states(
        self,
        *,
        limit: int | None = 500,
    ) -> list[dict[str, Any]]:
        if limit is None:
            return self._states

        return self._states[:limit]


@pytest.fixture
def registered_tools() -> dict[str, Any]:
    mcp = FakeMCP()
    client = FakeClient()

    register_tools(
        mcp,
        client,
    )

    return mcp.tools


@pytest.mark.asyncio
async def test_list_entities_filters_before_limit(
    registered_tools: dict[str, Any],
) -> None:
    result = await registered_tools[
        "list_entities"
    ](
        domain="switch",
        limit=10,
    )

    assert len(result) == 1
    assert (
        result[0]["entity_id"]
        == "switch.after_500"
    )


@pytest.mark.asyncio
async def test_list_automations_filters_before_limit(
    registered_tools: dict[str, Any],
) -> None:
    result = await registered_tools[
        "list_automations"
    ](
        limit=10,
    )

    assert len(result) == 1
    assert (
        result[0]["entity_id"]
        == "automation.after_500"
    )


@pytest.mark.asyncio
async def test_list_scripts_filters_before_limit(
    registered_tools: dict[str, Any],
) -> None:
    result = await registered_tools[
        "list_scripts"
    ](
        limit=10,
    )

    assert len(result) == 1
    assert (
        result[0]["entity_id"]
        == "script.after_500"
    )
