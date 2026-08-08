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

    async def entity_registry_for_display(
        self,
    ) -> dict[str, Any]:
        return {
            "entity_categories": {},
            "entities": [
                {
                    "ei": "sensor.direct",
                    "ai": "basement",
                    "di": "device_1",
                },
                {
                    "ei": "switch.inherited",
                    "di": "device_2",
                },
                {
                    "ei": "sensor.other",
                    "di": "device_3",
                },
            ],
        }

    async def device_registry(
        self,
    ) -> list[dict[str, Any]]:
        return [
            {
                "id": "device_1",
                "area_id": "garage",
            },
            {
                "id": "device_2",
                "area_id": "basement",
            },
            {
                "id": "device_3",
                "area_id": "garage",
            },
        ]

    async def area_registry(
        self,
    ) -> list[dict[str, Any]]:
        return [
            {
                "area_id": "basement",
                "name": "Basement",
            },
            {
                "area_id": "garage",
                "name": "Garage",
            },
        ]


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


@pytest.mark.asyncio
async def test_find_entities_by_area_direct_and_inherited(
    registered_tools: dict[str, Any],
) -> None:
    result = await registered_tools[
        "find_entities_by_area"
    ](
        area_name="Basement",
        limit=10,
    )

    assert result["total_entities"] == 2

    entities = result["entities"]

    assert entities[0]["ei"] == "sensor.direct"
    assert entities[0]["area_source"] == "entity"

    assert entities[1]["ei"] == "switch.inherited"
    assert entities[1]["area_source"] == "device"


@pytest.mark.asyncio
async def test_find_entities_by_area_case_insensitive(
    registered_tools: dict[str, Any],
) -> None:
    result = await registered_tools[
        "find_entities_by_area"
    ](
        area_name="basement",
        limit=10,
    )

    assert result["area"]["name"] == "Basement"


@pytest.mark.asyncio
async def test_find_entities_by_area_respects_entity_override(
    registered_tools: dict[str, Any],
) -> None:
    result = await registered_tools[
        "find_entities_by_area"
    ](
        area_name="Garage",
        limit=10,
    )

    entity_ids = {
        entity["ei"]
        for entity in result["entities"]
    }

    assert "sensor.direct" not in entity_ids
    assert "sensor.other" in entity_ids
