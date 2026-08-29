import json
from typing import Any

import pytest

from ha_mcp.diagnostics import DiagnosticContext
from ha_mcp.exceptions import (
    HomeAssistantAPIError,
    HomeAssistantValidationError,
)
from ha_mcp.health import summarize_home_health
from ha_mcp.tools import register_tools
from test_diagnostics import DiagnosticClient, FakeMCP


async def health(
    *,
    failed_source: str | None = None,
    area: str | None = None,
    floor: str | None = None,
    domain: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    context = await DiagnosticContext.from_client(
        DiagnosticClient(failed_source=failed_source)
    )
    return summarize_home_health(
        context,
        area=area,
        floor=floor,
        domain=domain,
        limit=limit,
    )


@pytest.mark.asyncio
async def test_global_health_is_attention_with_exact_underlying_counts() -> None:
    result = await health()

    assert result["diagnostic_complete"] is True
    assert result["health_status"] == "attention"
    assert result["summary"]["entity_counts"] == {
        "total": 13,
        "enabled": 12,
        "disabled": 1,
        "runtime_only": 1,
        "indeterminate_registry": 0,
        "available": 9,
        "unavailable": 2,
        "no_state": 1,
        "indeterminate": 0,
    }
    assert result["summary"]["device_counts"] == {
        "total": 9,
        "healthy": 3,
        "partial": 1,
        "unavailable": 1,
        "no_state": 1,
        "indeterminate": 0,
        "empty": 3,
    }
    assert result["summary"]["operational_observations"] == 3
    assert result["issue_counts"]["error"] == 0
    assert result["issue_counts"]["warning"] == result["total_findings"]


@pytest.mark.asyncio
async def test_affected_groups_use_canonical_disabled_no_state_semantics() -> None:
    class GroupClassificationClient(DiagnosticClient):
        async def entity_registry(self):
            registry = await super().entity_registry()
            return [
                {
                    **item,
                    **(
                        {"area_id": "area_target"}
                        if item["entity_id"]
                        in {"sensor.no_state", "sensor.disabled"}
                        else {}
                    ),
                }
                for item in registry
            ]

    context = await DiagnosticContext.from_client(GroupClassificationClient())
    result = summarize_home_health(
        context,
        area=None,
        floor=None,
        domain=None,
        limit=500,
    )
    entities = {
        item["entity_id"]: item for item in context.topology.entities
    }
    disabled = entities["sensor.disabled"]
    no_state = entities["sensor.no_state"]
    runtime_only = entities["sensor.runtime_only"]
    unknown = entities["sensor.unknown"]

    assert context._health_observation(disabled) == "disabled"
    assert context._health_observation(no_state) == "no_state"
    assert context._health_observation(runtime_only) == "available"
    assert context._health_observation(unknown) == "available"
    assert context._entity_issues(disabled) == []
    assert [item.code for item in context._entity_issues(no_state)] == [
        "entity_no_state"
    ]
    assert context._entity_issues(runtime_only) == []
    assert context._entity_issues(unknown) == []

    assert result["summary"]["entity_counts"] == {
        "total": 13,
        "enabled": 12,
        "disabled": 1,
        "runtime_only": 1,
        "indeterminate_registry": 0,
        "available": 9,
        "unavailable": 2,
        "no_state": 1,
        "indeterminate": 0,
    }
    area = next(item for item in result["areas"] if item["area_id"] == "area_target")
    floor = next(item for item in result["floors"] if item["floor_id"] == "floor_1")
    domain = next(item for item in result["domains"] if item["domain"] == "sensor")
    assert area["entities"] == 7
    assert area["unavailable_entities"] == 1
    assert area["no_state_entities"] == 1
    assert floor["entities"] == 7
    assert floor["unavailable_entities"] == 1
    assert floor["no_state_entities"] == 1
    assert domain["entities"] == 11
    assert domain["unavailable_entities"] == 1
    assert domain["no_state_entities"] == 1

    assert result["summary"]["suppressed_entity_findings"] == 2
    assert "device_scope_no_state" in {
        item["code"] for item in result["findings"]
    }


@pytest.mark.asyncio
async def test_healthy_and_empty_scoped_devices_do_not_create_findings() -> None:
    healthy = await health(domain="binary_sensor")
    empty_area = await health(area="area_empty")

    assert healthy["health_status"] == "healthy"
    assert healthy["total_findings"] == 0
    assert empty_area["health_status"] == "healthy"
    assert empty_area["summary"]["device_counts"]["empty"] == 0
    assert empty_area["total_findings"] == 0


@pytest.mark.asyncio
async def test_unavailable_device_suppresses_child_finding() -> None:
    result = await health(domain="switch")

    assert result["summary"]["entity_counts"]["unavailable"] == 1
    assert result["summary"]["device_counts"]["unavailable"] == 1
    assert result["summary"]["suppressed_entity_findings"] == 1
    assert [item["code"] for item in result["findings"]] == [
        "device_scope_unavailable"
    ]


@pytest.mark.asyncio
async def test_no_state_device_suppresses_child_but_not_disabled_entity() -> None:
    result = await health(domain="sensor", area="area_no_floor")
    global_result = await health()

    assert result["health_status"] == "healthy"
    assert result["total_findings"] == 0
    assert "device_scope_no_state" in {
        item["code"] for item in global_result["findings"]
    }
    assert global_result["summary"]["suppressed_entity_findings"] == 2


@pytest.mark.asyncio
async def test_partial_device_retains_child_without_device_partial() -> None:
    result = await health(area="Target", domain="sensor")
    codes = [item["code"] for item in result["findings"]]

    assert result["summary"]["device_counts"]["partial"] == 1
    assert "entity_unavailable" in codes
    assert "device_partial" not in codes


@pytest.mark.asyncio
async def test_filters_are_and_combined_and_use_effective_area_and_floor() -> None:
    target = await health(area="target", floor="Ground", domain="sensor")
    impossible = await health(area="Target", floor="Upper", domain="sensor")
    elsewhere = await health(area="area_elsewhere", domain="sensor")

    target_ids = {
        finding["subject"]["id"]
        for finding in target["findings"]
        if finding["subject"]["type"] == "entity"
    }
    assert target["scope"]["area"]["area_id"] == "area_target"
    assert target["scope"]["floor"]["floor_id"] == "floor_1"
    assert target["summary"]["entity_counts"]["total"] == 4
    assert "sensor.override_away" not in target_ids
    assert impossible["summary"]["entity_counts"]["total"] == 0
    assert impossible["summary"]["device_counts"]["total"] == 0
    assert elsewhere["summary"]["entity_counts"]["total"] == 1


@pytest.mark.asyncio
async def test_filter_lookup_validation_and_ambiguity() -> None:
    class AmbiguousClient(DiagnosticClient):
        async def area_registry(self):
            values = await super().area_registry()
            return [*values, {"area_id": "area_duplicate", "name": "Target"}]

        async def floor_registry(self):
            values = await super().floor_registry()
            return [*values, {"floor_id": "floor_duplicate", "name": "Ground"}]

    context = await DiagnosticContext.from_client(AmbiguousClient())
    with pytest.raises(HomeAssistantValidationError, match="Multiple.*areas"):
        summarize_home_health(
            context, area="Target", floor=None, domain=None, limit=50
        )
    with pytest.raises(HomeAssistantValidationError, match="Multiple.*floors"):
        summarize_home_health(
            context, area=None, floor="Ground", domain=None, limit=50
        )
    exact = summarize_home_health(
        context, area="area_target", floor="floor_1", domain=None, limit=50
    )
    assert exact["scope"]["area"]["area_id"] == "area_target"
    assert exact["scope"]["floor"]["floor_id"] == "floor_1"

    with pytest.raises(HomeAssistantValidationError, match="area not found"):
        await health(area="does-not-exist")
    with pytest.raises(HomeAssistantValidationError, match="floor not found"):
        await health(floor="does-not-exist")


@pytest.mark.asyncio
async def test_domain_filter_computes_scoped_device_health() -> None:
    result = await health(area="Target", domain="binary_sensor")

    assert result["summary"]["entity_counts"]["total"] == 1
    assert result["summary"]["device_counts"]["total"] == 0
    assert result["health_status"] == "healthy"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("source", "expected_status"),
    [
        ("states", "indeterminate"),
        ("entity_registry", "indeterminate"),
        ("device_registry", "indeterminate"),
        ("area_registry", "attention"),
        ("floor_registry", "attention"),
        ("config_entries", "attention"),
    ],
)
async def test_all_partial_sources_and_material_health_status(
    source: str, expected_status: str
) -> None:
    result = await health(failed_source=source)

    assert result["diagnostic_complete"] is False
    assert result["incomplete_sources"] == [source]
    assert result["health_status"] == expected_status
    serialized = json.dumps(result)
    assert "secret raw upstream failure" not in serialized
    if source == "config_entries":
        assert "unresolved_config_entry_reference" not in serialized


@pytest.mark.asyncio
async def test_incomplete_area_and_floor_sources_fail_safe_filtered_lookup() -> None:
    with pytest.raises(HomeAssistantAPIError, match="Unable to resolve area"):
        await health(failed_source="area_registry", area="Target")
    with pytest.raises(HomeAssistantAPIError, match="Unable to resolve floor"):
        await health(failed_source="floor_registry", floor="Ground")


@pytest.mark.asyncio
async def test_missing_sources_suppress_dependent_findings() -> None:
    expected_absent = {
        "states": {"entity_unavailable", "entity_no_state"},
        "device_registry": {"missing_referenced_device"},
        "area_registry": {"missing_referenced_area"},
        "floor_registry": {"missing_referenced_floor"},
        "config_entries": {"unresolved_config_entry_reference"},
    }
    for source, absent in expected_absent.items():
        result = await health(failed_source=source)
        codes = {item["code"] for item in result["findings"]}
        assert not codes & absent


@pytest.mark.asyncio
async def test_deterministic_ordering_slicing_and_exact_metadata() -> None:
    full = await health(limit=500)
    one = await health(limit=1)
    repeat = await health(limit=500)

    assert full == repeat
    assert one["total_findings"] == full["total_findings"]
    assert one["returned_findings"] == min(full["total_findings"], 1)
    assert one["findings"] == full["findings"][:1]
    for noun in ("areas", "floors", "domains"):
        assert one[f"total_{noun}"] == full[f"total_{noun}"]
        assert one[f"returned_{noun}"] == min(full[f"total_{noun}"], 1)
        assert one[noun] == full[noun][:1]


@pytest.mark.asyncio
async def test_structural_issues_are_deduplicated() -> None:
    result = await health()
    keys = [
        (item["code"], item["subject"]["type"], item["subject"]["id"])
        for item in result["findings"]
    ]
    assert len(keys) == len(set(keys))


@pytest.mark.asyncio
async def test_response_privacy_allowlist() -> None:
    serialized = json.dumps(await health(limit=500))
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
        "password",
        "options",
    ):
        assert forbidden not in serialized


@pytest.mark.asyncio
@pytest.mark.parametrize("limit", [0, 501])
async def test_tool_rejects_invalid_limits(limit: int) -> None:
    mcp = FakeMCP()
    register_tools(mcp, DiagnosticClient())
    with pytest.raises(HomeAssistantValidationError):
        await mcp.tools["summarize_home_health"](limit=limit)


@pytest.mark.asyncio
async def test_tool_rejects_blank_filters_and_invalid_domain() -> None:
    mcp = FakeMCP()
    register_tools(mcp, DiagnosticClient())

    with pytest.raises(HomeAssistantValidationError, match="Area filter"):
        await mcp.tools["summarize_home_health"](area=" ")
    with pytest.raises(HomeAssistantValidationError, match="Floor filter"):
        await mcp.tools["summarize_home_health"](floor=" ")
    with pytest.raises(HomeAssistantValidationError):
        await mcp.tools["summarize_home_health"](domain="not valid")


@pytest.mark.asyncio
async def test_tool_uses_one_context_load_and_accepts_boundary_limits() -> None:
    client = DiagnosticClient()
    mcp = FakeMCP()
    register_tools(mcp, client)

    await mcp.tools["summarize_home_health"](limit=1)
    assert client.calls == {
        "states": 1,
        "entity_registry": 1,
        "device_registry": 1,
        "area_registry": 1,
        "floor_registry": 1,
        "config_entries": 1,
    }
    result = await mcp.tools["summarize_home_health"](limit=500)
    assert result["returned_findings"] == result["total_findings"]


def test_exact_mcp_allowlist_and_read_only_surface() -> None:
    mcp = FakeMCP()
    register_tools(mcp, object())
    expected = {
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
    assert set(mcp.tools) == expected
    assert len(mcp.tools) == 26
    assert not any(
        token in name
        for name in mcp.tools
        for token in (
            "websocket_command",
            "rest_command",
            "call_service",
            "create",
            "update",
            "delete",
            "restart",
            "reload",
        )
    )
