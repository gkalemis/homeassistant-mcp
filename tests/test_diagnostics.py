import json
from typing import Any

import pytest

from ha_mcp.diagnostics import (
    DIAGNOSTIC_ENTITY_SCOPE,
    DiagnosticContext,
)
from ha_mcp.exceptions import (
    HomeAssistantAPIError,
    HomeAssistantValidationError,
)
from ha_mcp.tools import register_tools


class DiagnosticClient:
    def __init__(self, *, failed_source: str | None = None) -> None:
        self.failed_source = failed_source
        self.calls: dict[str, int] = {}

    def _result(self, source: str, value: Any) -> Any:
        self.calls[source] = self.calls.get(source, 0) + 1
        if self.failed_source == source:
            raise HomeAssistantAPIError("secret raw upstream failure")
        return value

    async def states(self, *, limit: int | None = 500):
        assert limit is None
        return self._result(
            "states",
            [
                {
                    "entity_id": "sensor.available",
                    "state": "21",
                    "attributes": {
                        "friendly_name": "Available Sensor",
                        "access_token": "SECRET_STATE_TOKEN",
                    },
                },
                {"entity_id": "sensor.unavailable", "state": "unavailable"},
                {"entity_id": "sensor.unknown", "state": "unknown"},
                {"entity_id": "switch.all_unavailable", "state": "unavailable"},
                {"entity_id": "sensor.override_in", "state": "on"},
                {"entity_id": "sensor.override_away", "state": "on"},
                {"entity_id": "sensor.missing_device", "state": "on"},
                {"entity_id": "sensor.missing_area", "state": "on"},
                {"entity_id": "sensor.missing_floor", "state": "on"},
                {
                    "entity_id": "sensor.runtime_only",
                    "state": "7",
                    "attributes": {"friendly_name": "Runtime Only"},
                },
                {"entity_id": "binary_sensor.area_extra", "state": "off"},
            ],
        )

    async def entity_registry(self):
        return self._result(
            "entity_registry",
            [
                {
                    "entity_id": "sensor.available",
                    "device_id": "device_mixed",
                    "platform": "example",
                    "unique_id": "SECRET_UNIQUE_ID",
                    "options": {"password": "SECRET_PASSWORD"},
                },
                {
                    "entity_id": "sensor.unavailable",
                    "device_id": "device_mixed",
                    "platform": "example",
                },
                {
                    "entity_id": "sensor.unknown",
                    "device_id": "device_healthy",
                    "platform": "example",
                },
                {
                    "entity_id": "switch.all_unavailable",
                    "device_id": "device_unavailable",
                    "platform": "example",
                },
                {
                    "entity_id": "sensor.no_state",
                    "device_id": "device_no_state",
                    "platform": "example",
                },
                {
                    "entity_id": "sensor.disabled",
                    "device_id": "device_no_state",
                    "platform": "example",
                    "disabled_by": "user",
                },
                {
                    "entity_id": "sensor.override_in",
                    "device_id": "device_elsewhere",
                    "area_id": "area_target",
                    "platform": "example",
                },
                {
                    "entity_id": "sensor.override_away",
                    "device_id": "device_target",
                    "area_id": "area_elsewhere",
                    "platform": "example",
                },
                {
                    "entity_id": "sensor.missing_device",
                    "device_id": "device_absent",
                    "platform": "example",
                },
                {
                    "entity_id": "sensor.missing_area",
                    "area_id": "area_absent",
                    "platform": "example",
                },
                {
                    "entity_id": "sensor.missing_floor",
                    "area_id": "area_lost",
                    "platform": "example",
                },
                {
                    "entity_id": "binary_sensor.area_extra",
                    "area_id": "area_target",
                    "platform": "example",
                },
            ],
        )

    async def device_registry(self):
        return self._result(
            "device_registry",
            [
                {
                    "id": "device_mixed",
                    "name": "Mixed Device",
                    "area_id": "area_target",
                    "manufacturer": "Example Corp",
                    "model": "Mix 1",
                    "config_entries": ["entry_example", "entry_absent"],
                    "connections": [["mac", "SECRET_MAC"]],
                    "identifiers": [["example", "SECRET_IDENTIFIER"]],
                    "configuration_url": "https://secret.invalid/device",
                },
                {
                    "id": "device_healthy",
                    "name": "Healthy Device",
                    "area_id": "area_target",
                    "config_entries": ["entry_example"],
                },
                {
                    "id": "device_unavailable",
                    "name": "Unavailable Device",
                    "config_entries": [],
                },
                {
                    "id": "device_no_state",
                    "name": "No State Device",
                    "config_entries": [],
                },
                {"id": "device_empty", "name": "Empty Device", "config_entries": []},
                {
                    "id": "device_target",
                    "name": "Target Device",
                    "area_id": "area_target",
                    "config_entries": [],
                },
                {
                    "id": "device_elsewhere",
                    "name": "Elsewhere Device",
                    "area_id": "area_elsewhere",
                    "config_entries": [],
                },
                {"id": "duplicate_a", "name": "Duplicate", "config_entries": []},
                {"id": "duplicate_b", "name": "Duplicate", "config_entries": []},
            ],
        )

    async def area_registry(self):
        return self._result(
            "area_registry",
            [
                {"area_id": "area_target", "name": "Target", "floor_id": "floor_1"},
                {
                    "area_id": "area_elsewhere",
                    "name": "Elsewhere",
                    "floor_id": "floor_2",
                },
                {"area_id": "area_empty", "name": "Empty", "floor_id": None},
                {"area_id": "area_no_floor", "name": "No Floor", "floor_id": None},
                {
                    "area_id": "area_lost",
                    "name": "Lost Floor",
                    "floor_id": "floor_absent",
                },
            ],
        )

    async def floor_registry(self):
        return self._result(
            "floor_registry",
            [
                {"floor_id": "floor_1", "name": "Ground"},
                {"floor_id": "floor_2", "name": "Upper"},
            ],
        )

    async def config_entries(self):
        return self._result(
            "config_entries",
            [
                {
                    "entry_id": "entry_example",
                    "domain": "example",
                    "title": "Private Installation Title",
                    "data": {"token": "SECRET_CONFIG_TOKEN"},
                    "options": {"url": "https://secret.invalid"},
                }
            ],
        )


class FakeMCP:
    def __init__(self) -> None:
        self.tools: dict[str, Any] = {}

    def tool(self):
        def decorator(func):
            self.tools[func.__name__] = func
            return func

        return decorator


async def make_context(failed_source: str | None = None) -> DiagnosticContext:
    return await DiagnosticContext.from_client(
        DiagnosticClient(failed_source=failed_source)
    )


def issue_codes(result: dict[str, Any]) -> list[str]:
    return [item["code"] for item in result["issues"]]


@pytest.mark.asyncio
async def test_context_fetches_each_source_once() -> None:
    client = DiagnosticClient()
    await DiagnosticContext.from_client(client)

    assert client.calls == {
        "states": 1,
        "entity_registry": 1,
        "device_registry": 1,
        "area_registry": 1,
        "floor_registry": 1,
        "config_entries": 1,
    }


@pytest.mark.asyncio
async def test_entity_availability_registry_and_relationship_semantics() -> None:
    context = await make_context()

    available = context.diagnose_entity("sensor.available", 50)
    unavailable = context.diagnose_entity("sensor.unavailable", 50)
    unknown = context.diagnose_entity("sensor.unknown", 50)
    no_state = context.diagnose_entity("sensor.no_state", 50)
    disabled = context.diagnose_entity("sensor.disabled", 50)
    runtime_only = context.diagnose_entity("sensor.runtime_only", 50)
    override = context.diagnose_entity("sensor.override_in", 50)

    assert available["entity_scope"] == DIAGNOSTIC_ENTITY_SCOPE
    assert available["entity"]["availability"] == "available"
    assert unavailable["entity"]["availability"] == "unavailable"
    unavailable_issues = {
        item["code"]: item for item in unavailable["issues"]
    }
    assert unavailable_issues["entity_unavailable"] == {
        "code": "entity_unavailable",
        "severity": "warning",
        "summary": "Entity currently reports unavailable.",
        "subject": {"type": "entity", "id": "sensor.unavailable"},
    }
    assert unavailable["issue_counts"]["error"] == 0
    assert unknown["entity"]["availability"] == "available"
    assert unknown["issues"] == []
    assert no_state["entity"]["availability"] == "no_state"
    assert issue_codes(no_state) == ["entity_no_state"]
    assert disabled["entity"]["registry_status"] == "disabled"
    assert disabled["issues"] == []
    assert runtime_only["entity"]["registry_status"] == "absent"
    assert runtime_only["issues"] == []
    assert override["entity"]["area_source"] == "entity"
    assert override["entity"]["area_name"] == "Target"
    assert override["entity"]["floor_name"] == "Ground"


@pytest.mark.asyncio
async def test_entity_missing_reference_issues_and_not_found() -> None:
    context = await make_context()

    assert issue_codes(context.diagnose_entity("sensor.missing_device", 50)) == [
        "missing_referenced_device"
    ]
    assert issue_codes(context.diagnose_entity("sensor.missing_area", 50)) == [
        "missing_referenced_area"
    ]
    assert issue_codes(context.diagnose_entity("sensor.missing_floor", 50)) == [
        "missing_referenced_floor"
    ]
    with pytest.raises(HomeAssistantValidationError, match="entity not found"):
        context.diagnose_entity("sensor.absent", 50)


@pytest.mark.asyncio
async def test_device_aggregate_health_states() -> None:
    context = await make_context()

    assert context.diagnose_device("device_healthy", 50)["device"][
        "aggregate_health"
    ] == "healthy"
    assert context.diagnose_device("device_mixed", 50)["device"][
        "aggregate_health"
    ] == "partial"
    assert context.diagnose_device("device_unavailable", 50)["device"][
        "aggregate_health"
    ] == "unavailable"
    no_state = context.diagnose_device("device_no_state", 50)
    assert no_state["device"]["aggregate_health"] == "no_state"
    assert no_state["entity_counts"]["disabled"] == 1
    assert no_state["entity_counts"]["no_state"] == 1
    assert context.diagnose_device("device_empty", 50)["device"][
        "aggregate_health"
    ] == "empty"


@pytest.mark.asyncio
async def test_device_config_entries_ambiguity_and_counts() -> None:
    context = await make_context()
    result = context.diagnose_device("Mixed Device", 50)

    assert result["config_entry_counts"] == {
        "referenced": 2,
        "resolved": 1,
        "unresolved": 1,
        "indeterminate": 0,
    }
    assert result["integrations"] == ["example"]
    assert "unresolved_config_entry_reference" in issue_codes(result)
    assert result["entity_counts"]["available"] == 1
    assert result["entity_counts"]["unavailable"] == 1
    with pytest.raises(HomeAssistantValidationError, match="Multiple"):
        context.diagnose_device("Duplicate", 50)


@pytest.mark.asyncio
async def test_device_sorting_before_slicing_and_exact_counts() -> None:
    context = await make_context()
    result = context.diagnose_device("device_mixed", 1)

    assert result["total_entities"] == 2
    assert result["returned_entities"] == 1
    assert result["entities"][0]["entity_id"] == "sensor.available"
    assert result["total_issues"] == 2
    assert result["returned_issues"] == 1
    assert result["issue_counts"] == {"error": 0, "warning": 2}


@pytest.mark.asyncio
async def test_area_effective_membership_empty_and_floor_semantics() -> None:
    context = await make_context()
    target = context.diagnose_area("Target", 50)
    empty = context.diagnose_area("area_empty", 50)
    no_floor = context.diagnose_area("area_no_floor", 50)
    lost = context.diagnose_area("area_lost", 50)

    entity_ids = [item["entity_id"] for item in target["entities"]]
    device_ids = [item["device_id"] for item in target["devices"]]
    assert "sensor.override_in" in entity_ids
    assert "sensor.override_away" not in entity_ids
    assert "device_target" in device_ids
    assert "device_elsewhere" not in device_ids
    assert target["entity_counts"] == {
        "total": 5,
        "enabled": 5,
        "disabled": 0,
        "runtime_only": 0,
        "indeterminate_registry": 0,
        "available": 4,
        "unavailable": 1,
        "no_state": 0,
        "indeterminate": 0,
    }
    assert target["device_counts"] == {"total": 3}
    assert target["domains"] == [
        {"domain": "binary_sensor", "entities": 1},
        {"domain": "sensor", "entities": 4},
    ]
    assert empty["total_entities"] == empty["total_devices"] == 0
    assert empty["issues"] == []
    assert no_floor["area"]["floor_id"] is None
    assert no_floor["issues"] == []
    assert issue_codes(lost) == ["missing_referenced_floor"]


@pytest.mark.asyncio
async def test_area_sorting_occurs_before_slicing() -> None:
    result = (await make_context()).diagnose_area("area_target", 1)

    assert result["total_devices"] == 3
    assert result["returned_devices"] == 1
    assert result["devices"][0]["device_id"] == "device_healthy"
    assert result["total_entities"] == 5
    assert result["returned_entities"] == 1
    assert result["entities"][0]["entity_id"] == "binary_sensor.area_extra"
    assert result["total_domains"] == 2
    assert result["returned_domains"] == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "source",
    [
        "states",
        "entity_registry",
        "device_registry",
        "area_registry",
        "floor_registry",
        "config_entries",
    ],
)
async def test_partial_sources_are_normalized_and_suppress_false_issues(
    source: str,
) -> None:
    context = await make_context(source)
    assert context._base_response() == {
        "entity_scope": DIAGNOSTIC_ENTITY_SCOPE,
        "diagnostic_complete": False,
        "incomplete_sources": [source],
    }

    if source == "states":
        result = context.diagnose_device("device_mixed", 50)
        assert result["device"]["aggregate_health"] == "indeterminate"
        assert result["entity_counts"]["no_state"] == 0
        assert not {"entity_unavailable", "entity_no_state"} & set(
            issue_codes(result)
        )
    elif source == "device_registry":
        result = context.diagnose_entity("sensor.missing_device", 50)
        assert "missing_referenced_device" not in issue_codes(result)
    elif source == "area_registry":
        result = context.diagnose_entity("sensor.missing_area", 50)
        assert "missing_referenced_area" not in issue_codes(result)
    elif source == "floor_registry":
        result = context.diagnose_entity("sensor.missing_floor", 50)
        assert "missing_referenced_floor" not in issue_codes(result)
    elif source == "config_entries":
        result = context.diagnose_device("device_mixed", 50)
        assert "unresolved_config_entry_reference" not in issue_codes(result)
        assert result["config_entry_counts"]["indeterminate"] == 2
    else:
        result = context.diagnose_entity("sensor.runtime_only", 50)
        assert result["entity"]["registry_status"] == "indeterminate"
        device = context.diagnose_device("device_mixed", 50)
        assert device["device"]["aggregate_health"] == "indeterminate"


@pytest.mark.asyncio
async def test_not_found_with_incomplete_required_source_is_indeterminate() -> None:
    context = await make_context("entity_registry")
    with pytest.raises(HomeAssistantAPIError, match="incomplete diagnostic sources"):
        context.diagnose_entity("sensor.absent", 50)


@pytest.mark.asyncio
async def test_issue_deduplication_and_deterministic_order() -> None:
    context = await make_context()
    result = context.diagnose_area("area_target", 500)
    keys = [
        (
            issue["severity"],
            issue["code"],
            issue["subject"]["type"],
            issue["subject"]["id"],
        )
        for issue in result["issues"]
    ]
    assert keys == sorted(keys)
    assert len(keys) == len(set(keys))


@pytest.mark.asyncio
async def test_diagnostic_responses_do_not_leak_raw_or_secret_fields() -> None:
    context = await make_context()
    serialized = json.dumps(
        {
            "entity": context.diagnose_entity("sensor.available", 500),
            "device": context.diagnose_device("device_mixed", 500),
            "area": context.diagnose_area("area_target", 500),
        }
    )

    for forbidden in (
        "SECRET_",
        "access_token",
        "unique_id",
        "connections",
        "identifiers",
        "configuration_url",
        "Private Installation Title",
        "secret.invalid",
        "entry_example",
        "entry_absent",
        "raw upstream failure",
    ):
        assert forbidden not in serialized


@pytest.mark.asyncio
@pytest.mark.parametrize("limit", [0, 501])
async def test_tool_limit_validation(limit: int) -> None:
    mcp = FakeMCP()
    register_tools(mcp, DiagnosticClient())

    for tool_name, arguments in (
        ("diagnose_entity", {"entity_id": "sensor.available"}),
        ("diagnose_device", {"device": "device_mixed"}),
        ("diagnose_area", {"area": "area_target"}),
    ):
        with pytest.raises(HomeAssistantValidationError):
            await mcp.tools[tool_name](**arguments, limit=limit)


@pytest.mark.asyncio
async def test_tool_limits_one_and_five_hundred_and_lookup_validation() -> None:
    mcp = FakeMCP()
    register_tools(mcp, DiagnosticClient())

    entity = await mcp.tools["diagnose_entity"]("sensor.available", limit=1)
    device = await mcp.tools["diagnose_device"]("device_mixed", limit=500)
    area = await mcp.tools["diagnose_area"]("area_target", limit=1)
    assert entity["returned_related_entities"] == 1
    assert device["returned_entities"] == device["total_entities"]
    assert area["returned_entities"] == min(area["total_entities"], 1)
    with pytest.raises(HomeAssistantValidationError):
        await mcp.tools["diagnose_entity"]("not-an-entity", limit=50)
    with pytest.raises(HomeAssistantValidationError, match="Device lookup"):
        await mcp.tools["diagnose_device"](" ", limit=50)
    with pytest.raises(HomeAssistantValidationError, match="Area lookup"):
        await mcp.tools["diagnose_area"](" ", limit=50)
