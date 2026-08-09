from typing import Any

import pytest

from ha_mcp.exceptions import HomeAssistantValidationError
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
                {
                    "ei": "sensor.room_1_direct",
                    "ai": "room_1",
                    "di": "device_2",
                },
                {
                    "ei": "sensor.garage_override",
                    "ai": "garage",
                    "di": "device_2",
                },
                {
                    "ei": "sensor.unassigned",
                },
                {
                    "ei": "sensor.no_floor",
                    "ai": "no_floor",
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
                "floor_id": "basement_floor",
            },
            {
                "area_id": "garage",
                "name": "Garage",
                "floor_id": "upper_floor",
            },
            {
                "area_id": "room_1",
                "name": "Room 1",
                "floor_id": "basement_floor",
            },
            {
                "area_id": "no_floor",
                "name": "No Floor",
                "floor_id": None,
            },
        ]

    async def floor_registry(
        self,
    ) -> list[dict[str, Any]]:
        return [
            {
                "floor_id": "basement_floor",
                "name": "Basement Floor",
            },
            {
                "floor_id": "upper_floor",
                "name": "Upper Floor",
            },
        ]

    async def config_entries(
        self,
    ) -> list[dict[str, Any]]:
        return []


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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("tool_name", "items_key", "total_key", "returned_key", "total"),
    [
        (
            "get_entity_registry",
            "entities",
            "total_entities",
            "returned_entities",
            7,
        ),
        (
            "get_device_registry",
            "devices",
            "total_devices",
            "returned_devices",
            3,
        ),
        (
            "get_area_registry",
            "areas",
            "total_areas",
            "returned_areas",
            4,
        ),
        (
            "get_floor_registry",
            "floors",
            "total_floors",
            "returned_floors",
            2,
        ),
    ],
)
async def test_registry_tools_slice_and_report_counts(
    registered_tools: dict[str, Any],
    tool_name: str,
    items_key: str,
    total_key: str,
    returned_key: str,
    total: int,
) -> None:
    result = await registered_tools[tool_name](limit=1)

    assert len(result[items_key]) == 1
    assert result[total_key] == total
    assert result[returned_key] == 1


@pytest.mark.asyncio
async def test_find_entities_by_area_limits_after_resolution(
    registered_tools: dict[str, Any],
) -> None:
    result = await registered_tools[
        "find_entities_by_area"
    ](
        area_name="Basement",
        limit=1,
    )

    assert result["total_entities"] == 2
    assert result["returned_entities"] == 1
    assert len(result["entities"]) == 1


@pytest.mark.asyncio
async def test_find_entities_by_floor_resolves_hierarchy(
    registered_tools: dict[str, Any],
) -> None:
    result = await registered_tools[
        "find_entities_by_floor"
    ](
        floor_name="basement floor",
        limit=10,
    )

    entities = {
        entity["ei"]: entity
        for entity in result["entities"]
    }

    assert result["floor"]["floor_id"] == "basement_floor"
    assert result["total_areas"] == 2
    assert result["total_entities"] == 3
    assert entities["sensor.direct"]["area_source"] == "entity"
    assert entities["switch.inherited"]["area_source"] == "device"
    assert entities["sensor.room_1_direct"]["resolved_area_id"] == (
        "room_1"
    )
    assert all(
        entity["resolved_floor_id"] == "basement_floor"
        for entity in entities.values()
    )
    assert "sensor.garage_override" not in entities
    assert "sensor.unassigned" not in entities
    assert "sensor.no_floor" not in entities


@pytest.mark.asyncio
async def test_find_entities_by_floor_entity_override_wins(
    registered_tools: dict[str, Any],
) -> None:
    result = await registered_tools[
        "find_entities_by_floor"
    ](
        floor_name="Upper Floor",
        limit=10,
    )

    entities = {
        entity["ei"]: entity
        for entity in result["entities"]
    }

    assert "sensor.direct" not in entities
    assert entities["sensor.garage_override"]["area_source"] == (
        "entity"
    )
    assert entities["sensor.other"]["area_source"] == "device"


@pytest.mark.asyncio
async def test_find_entities_by_floor_limits_after_resolution(
    registered_tools: dict[str, Any],
) -> None:
    result = await registered_tools[
        "find_entities_by_floor"
    ](
        floor_name="Basement Floor",
        limit=1,
    )

    assert len(result["areas"]) == 1
    assert result["total_areas"] == 2
    assert result["returned_areas"] == 1
    # The third match belongs to Room 1, which is omitted from the
    # sliced area response but remains part of topology resolution.
    assert result["total_entities"] == 3
    assert result["returned_entities"] == 1
    assert len(result["entities"]) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("floor_name", "message"),
    [
        ("", "Floor name cannot be empty"),
        ("Attic", "Home Assistant floor not found"),
    ],
)
async def test_find_entities_by_floor_rejects_invalid_name(
    registered_tools: dict[str, Any],
    floor_name: str,
    message: str,
) -> None:
    with pytest.raises(
        HomeAssistantValidationError,
        match=message,
    ):
        await registered_tools[
            "find_entities_by_floor"
        ](
            floor_name=floor_name,
            limit=10,
        )


@pytest.mark.asyncio
async def test_floor_tools_preserve_maximum_limit(
    registered_tools: dict[str, Any],
) -> None:
    with pytest.raises(HomeAssistantValidationError):
        await registered_tools[
            "get_floor_registry"
        ](
            limit=501
        )
