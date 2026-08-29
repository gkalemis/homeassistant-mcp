from typing import Any

import pytest

from ha_mcp.topology import ENTITY_SCOPE, TopologySnapshot
from ha_mcp.tools import register_tools


def make_snapshot() -> TopologySnapshot:
    return TopologySnapshot.build(
        states=[
            {
                "entity_id": "sensor.inherited",
                "state": "21",
                "attributes": {"friendly_name": "Inherited Temperature"},
            },
            {"entity_id": "camera.override", "state": "idle"},
            {"entity_id": "switch.unavailable", "state": "unavailable"},
            {"entity_id": "sensor.unknown", "state": "unknown"},
            {"entity_id": "sensor.state_only", "state": "7"},
            {"entity_id": "sensor.missing_refs", "state": "on"},
            {"entity_id": "sensor.missing_floor", "state": "on"},
        ],
        registry_entities=[
            {"ei": "sensor.inherited", "di": "device_b", "pl": "tplink"},
            {
                "ei": "camera.override",
                "di": "device_b",
                "ai": "garage",
                "pl": "tplink",
                "en": "Garage Camera",
            },
            {
                "ei": "switch.unavailable",
                "di": "device_a",
                "ai": "basement",
                "pl": "mqtt",
            },
            {"ei": "sensor.unknown", "di": "device_a", "pl": "mqtt"},
            {"ei": "binary_sensor.no_state", "di": "device_a", "pl": "mqtt"},
            {
                "ei": "sensor.missing_refs",
                "di": "missing_device",
                "ai": "missing_area",
                "pl": "orphan",
            },
            {
                "ei": "sensor.missing_floor",
                "ai": "lost",
                "pl": "orphan",
            },
        ],
        devices=[
            {
                "id": "device_b",
                "name": "Beta Camera",
                "area_id": "room_1",
                "config_entries": ["entry_tplink", "entry_cloud"],
            },
            {
                "id": "device_a",
                "name": "Alpha Relay",
                "area_id": "basement",
                "config_entries": ["entry_mqtt"],
            },
            {
                "id": "device_missing_area",
                "name": "Orphan Device",
                "area_id": "missing_area",
                "config_entries": ["missing_entry"],
            },
        ],
        areas=[
            {"area_id": "garage", "name": "Garage", "floor_id": "upper"},
            {"area_id": "room_1", "name": "Room 1", "floor_id": "lower"},
            {"area_id": "lost", "name": "Lost", "floor_id": "missing_floor"},
            {
                "area_id": "basement",
                "name": "Basement",
                "floor_id": "lower",
            },
        ],
        floors=[
            {"floor_id": "upper", "name": "2nd Floor"},
            {"floor_id": "lower", "name": "Basement Floor"},
        ],
        config_entries=[
            {"entry_id": "entry_tplink", "domain": "tplink", "title": "Tapo"},
            {"entry_id": "entry_cloud", "domain": "cloud", "title": "Cloud"},
            {"entry_id": "entry_mqtt", "domain": "mqtt", "title": "MQTT"},
        ],
    )


def by_entity(snapshot: TopologySnapshot, entity_id: str) -> dict[str, Any]:
    return next(item for item in snapshot.entities if item["entity_id"] == entity_id)


def test_effective_area_and_floor_resolution() -> None:
    snapshot = make_snapshot()
    inherited = by_entity(snapshot, "sensor.inherited")
    override = by_entity(snapshot, "camera.override")

    assert (inherited["area_name"], inherited["area_source"]) == (
        "Room 1",
        "device",
    )
    assert inherited["floor_name"] == "Basement Floor"
    assert (override["area_name"], override["area_source"]) == (
        "Garage",
        "entity",
    )
    assert override["floor_name"] == "2nd Floor"


def test_missing_references_are_safe_and_compact() -> None:
    snapshot = make_snapshot()
    entity = by_entity(snapshot, "sensor.missing_refs")
    device = next(
        item for item in snapshot.devices if item["device_id"] == "device_missing_area"
    )

    assert entity["device_name"] is None
    assert entity["area_id"] == "missing_area"
    assert entity["area_name"] is None
    assert entity["floor_id"] is None
    assert device["area_name"] is None
    assert device["integrations"] == []
    assert set(entity).isdisjoint(
        {"attributes", "connections", "identifiers", "configuration_url"}
    )


def test_entity_with_missing_floor_reference_is_normalized() -> None:
    entity = by_entity(make_snapshot(), "sensor.missing_floor")

    assert entity["area_id"] == "lost"
    assert entity["area_name"] == "Lost"
    assert entity["area_source"] == "entity"
    assert entity["floor_id"] == "missing_floor"
    assert entity["floor_name"] is None


def test_state_only_registry_only_and_availability_semantics() -> None:
    snapshot = make_snapshot()
    state_only = by_entity(snapshot, "sensor.state_only")
    no_state = by_entity(snapshot, "binary_sensor.no_state")
    unknown = by_entity(snapshot, "sensor.unknown")

    assert state_only["registry_present"] is False
    assert state_only["availability"] == "available"
    assert no_state["availability"] == "no_state"
    assert unknown["availability"] == "available"
    assert by_entity(snapshot, "switch.unavailable")["availability"] == "unavailable"


def test_multiple_device_config_entries_and_platforms() -> None:
    snapshot = make_snapshot()
    device = next(item for item in snapshot.devices if item["device_id"] == "device_b")
    entity = by_entity(snapshot, "sensor.inherited")

    assert device["integrations"] == ["cloud", "tplink"]
    assert entity["integrations"] == ["cloud", "tplink"]
    assert entity["platform"] == "tplink"
    integrations = {
        item["domain"]: item for item in snapshot.integrations
    }
    assert integrations["cloud"]["devices"] == 1
    assert integrations["cloud"]["entities"] == 2
    assert integrations["mqtt"]["devices"] == 1
    assert integrations["mqtt"]["entities"] == 3
    assert integrations["orphan"]["config_entries"] == 0
    assert integrations["orphan"]["entities"] == 2


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"text": "Garage Camera"}, ["camera.override"]),
        ({"text": "state_only"}, ["sensor.state_only"]),
        ({"domain": "camera"}, ["camera.override"]),
        ({"device": "Beta"}, ["camera.override", "sensor.inherited"]),
        ({"area": "Room 1"}, ["sensor.inherited"]),
        ({"floor": "2nd"}, ["camera.override"]),
        ({"integration": "cloud"}, ["camera.override", "sensor.inherited"]),
        ({"state": "unknown"}, ["sensor.unknown"]),
        ({"availability": "unavailable"}, ["switch.unavailable"]),
    ],
)
def test_entity_filters(filters: dict[str, str], expected: list[str]) -> None:
    result = make_snapshot().search_entities(**filters)
    assert [item["entity_id"] for item in result] == expected


def test_entity_filters_are_and_combined() -> None:
    snapshot = make_snapshot()
    assert [
        item["entity_id"]
        for item in snapshot.search_entities(
            domain="sensor", floor="Basement", integration="tplink", state="21"
        )
    ] == ["sensor.inherited"]
    assert snapshot.search_entities(domain="camera", state="21") == []


def test_device_filters_and_availability() -> None:
    snapshot = make_snapshot()
    assert [
        item["device_id"]
        for item in snapshot.search_devices(
            text="Beta", floor="Basement", integration="cloud", availability="available"
        )
    ] == ["device_b"]
    assert snapshot.search_devices(text="Beta", availability="unavailable") == []


def test_deterministic_sorting() -> None:
    snapshot = make_snapshot()
    assert [item["entity_id"] for item in snapshot.entities] == sorted(
        item["entity_id"] for item in snapshot.entities
    )
    assert [item["device_id"] for item in snapshot.devices] == [
        "device_a",
        "device_b",
        "device_missing_area",
    ]
    assert [item["name"] for item in snapshot.areas] == [
        "Lost",
        "Garage",
        "Basement",
        "Room 1",
    ]


class FakeMCP:
    def __init__(self) -> None:
        self.tools: dict[str, Any] = {}

    def tool(self):
        def decorator(func):
            self.tools[func.__name__] = func
            return func

        return decorator


class SnapshotClient:
    def __init__(self, snapshot: TopologySnapshot) -> None:
        self.snapshot = snapshot

    async def states(self, *, limit: int | None = 500):
        states = [
            {
                "entity_id": item["entity_id"],
                "state": item["state"],
                "attributes": {"friendly_name": item["name"]},
            }
            for item in self.snapshot.entities
            if item["state"] is not None
        ]
        return states if limit is None else states[:limit]

    async def entity_registry_for_display(self):
        return {"entity_categories": {}, "entities": list(self.snapshot.registry_entities)}

    async def device_registry(self):
        return [
            {
                "id": item["device_id"],
                "name": item["name"],
                "area_id": item["area_id"],
                "config_entries": [],
            }
            for item in self.snapshot.devices
        ]

    async def area_registry(self):
        return [
            {"area_id": item["area_id"], "name": item["name"], "floor_id": item["floor_id"]}
            for item in self.snapshot.areas
        ]

    async def floor_registry(self):
        return list(self.snapshot.floors)

    async def config_entries(self):
        return []


@pytest.fixture
def topology_tools() -> dict[str, Any]:
    mcp = FakeMCP()
    register_tools(mcp, SnapshotClient(make_snapshot()))
    return mcp.tools


@pytest.mark.asyncio
async def test_search_filters_before_slicing_and_counts(topology_tools) -> None:
    result = await topology_tools["search_entities"](domain="sensor", limit=1)

    assert result["entity_scope"] == ENTITY_SCOPE
    assert result["total_entities"] == 5
    assert result["returned_entities"] == 1
    assert len(result["entities"]) == 1


@pytest.mark.asyncio
async def test_search_devices_counts_and_slicing(topology_tools) -> None:
    result = await topology_tools["search_devices"](limit=1)

    assert result["total_devices"] == 3
    assert result["returned_devices"] == 1
    assert len(result["devices"]) == 1


@pytest.mark.asyncio
async def test_topology_summary_is_consistent_and_bounded(topology_tools) -> None:
    result = await topology_tools["summarize_home_topology"](limit=1)

    assert result["entity_counts"] == {
        "total": 8,
        "available": 6,
        "unavailable": 1,
        "no_state": 1,
    }
    for noun in ("floors", "areas", "devices", "integrations", "domains"):
        assert len(result[noun]) <= 1
        assert result[f"returned_{noun}"] == min(result[f"total_{noun}"], 1)
    assert {"areas", "devices", "entities"} <= set(result["floors"][0])
    assert {"devices", "entities"} <= set(result["areas"][0])

    full = await topology_tools["summarize_home_topology"](limit=500)
    floors = {item["floor_id"]: item for item in full["floors"]}
    areas = {item["area_id"]: item for item in full["areas"]}
    assert floors["lower"] == {
        "floor_id": "lower",
        "name": "Basement Floor",
        "areas": 2,
        "devices": 2,
        "entities": 4,
    }
    assert floors["upper"] == {
        "floor_id": "upper",
        "name": "2nd Floor",
        "areas": 1,
        "devices": 0,
        "entities": 1,
    }
    assert areas["basement"]["devices"] == 1
    assert areas["basement"]["entities"] == 3
    assert areas["room_1"]["devices"] == 1
    assert areas["room_1"]["entities"] == 1
    assert areas["garage"]["devices"] == 0
    assert areas["garage"]["entities"] == 1
    assert areas["lost"]["devices"] == 0
    assert areas["lost"]["entities"] == 1


@pytest.mark.asyncio
async def test_floor_areas_sort_before_slicing_without_limiting_resolution(
    topology_tools,
) -> None:
    result = await topology_tools["find_entities_by_floor"](
        "Basement Floor", limit=1
    )

    assert [area["area_id"] for area in result["areas"]] == ["basement"]
    assert result["total_areas"] == 2
    assert result["returned_areas"] == 1
    assert result["total_entities"] == 4
    assert any(
        entity["resolved_area_id"] == "room_1"
        for entity in make_snapshot().find_registry_entities_by_floor(
            "Basement Floor"
        )[2]
    )


@pytest.mark.asyncio
async def test_area_and_floor_tools_use_shared_snapshot(monkeypatch) -> None:
    calls = 0
    snapshot = make_snapshot()

    async def fake_from_client(cls, client):
        nonlocal calls
        calls += 1
        return snapshot

    monkeypatch.setattr(TopologySnapshot, "from_client", classmethod(fake_from_client))
    mcp = FakeMCP()
    register_tools(mcp, object())

    area = await mcp.tools["find_entities_by_area"]("Room 1", limit=10)
    floor = await mcp.tools["find_entities_by_floor"]("Basement Floor", limit=10)

    assert calls == 2
    assert area["total_entities"] == 1
    assert floor["total_entities"] == 4


def test_registered_tool_allowlist_has_no_generic_or_write_tool() -> None:
    mcp = FakeMCP()
    register_tools(mcp, object())

    assert set(mcp.tools) == {
        "home_assistant_status",
        "home_assistant_websocket_status",
        "get_config",
        "check_configuration",
        "list_services",
        "get_states",
        "get_entity",
        "list_entities",
        "list_automations",
        "list_scripts",
        "get_history",
        "get_logbook",
        "diagnose_automation",
        "get_entity_registry",
        "get_device_registry",
        "get_area_registry",
        "get_floor_registry",
        "find_entities_by_area",
        "find_entities_by_floor",
        "search_entities",
        "search_devices",
        "summarize_home_topology",
        "diagnose_entity",
        "diagnose_device",
        "diagnose_area",
        "summarize_home_health",
    }
    assert all(
        token not in name
        for name in mcp.tools
        for token in ("websocket_command", "call_service", "create", "update", "delete")
    )
