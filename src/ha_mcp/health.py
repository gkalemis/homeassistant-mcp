from dataclasses import dataclass
from typing import Any, Literal

from .diagnostics import (
    DIAGNOSTIC_ENTITY_SCOPE,
    SOURCE_ORDER,
    DiagnosticContext,
    DiagnosticIssue,
    _deduplicate_issues,
)
from .exceptions import HomeAssistantAPIError, HomeAssistantValidationError


_OPERATIONAL_CODES = {"entity_unavailable", "entity_no_state"}
_FINDING_CODE_ORDER = {
    "device_scope_unavailable": 0,
    "device_scope_no_state": 1,
    "entity_unavailable": 2,
    "entity_no_state": 3,
    "missing_referenced_device": 4,
    "missing_referenced_area": 5,
    "missing_referenced_floor": 6,
    "unresolved_config_entry_reference": 7,
}
_DEVICE_HEALTH_VALUES = (
    "healthy",
    "partial",
    "unavailable",
    "no_state",
    "indeterminate",
    "empty",
)


@dataclass(frozen=True)
class HealthScope:
    area: dict[str, Any] | None
    floor: dict[str, Any] | None
    domain: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "area": (
                {"area_id": self.area["area_id"], "name": self.area["name"]}
                if self.area
                else None
            ),
            "floor": (
                {"floor_id": self.floor["floor_id"], "name": self.floor["name"]}
                if self.floor
                else None
            ),
            "domain": self.domain,
        }


def _lookup(
    items: tuple[dict[str, Any], ...],
    query: str,
    *,
    id_key: str,
    kind: str,
    source_complete: bool,
) -> dict[str, Any]:
    exact = next((item for item in items if item[id_key] == query), None)
    if exact is not None:
        return exact
    matches = [
        item
        for item in items
        if (item.get("name") or "").casefold() == query.casefold()
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise HomeAssistantValidationError(
            f"Multiple Home Assistant {kind}s have that name; use {id_key}"
        )
    if not source_complete:
        raise HomeAssistantAPIError(
            f"Unable to resolve {kind} scope from incomplete diagnostic sources"
        )
    raise HomeAssistantValidationError(
        f"Home Assistant {kind} not found: {query!r}"
    )


def _finding_sort_key(item: dict[str, Any]) -> tuple[Any, ...]:
    context = item.get("context", {})
    subject = item["subject"]
    return (
        0 if item["category"] == "operational" else 1,
        _FINDING_CODE_ORDER[item["code"]],
        (context.get("floor_name") or "").casefold(),
        (context.get("area_name") or "").casefold(),
        subject["type"],
        subject["id"],
    )


def _issue_finding(
    issue: DiagnosticIssue,
    entity_by_id: dict[str, dict[str, Any]],
    device_by_id: dict[str, dict[str, Any]],
    area_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    entity = entity_by_id.get(issue.subject_id)
    device = device_by_id.get(issue.subject_id)
    area = area_by_id.get(issue.subject_id)
    subject: dict[str, Any] = {
        "type": issue.subject_type,
        "id": issue.subject_id,
    }
    named = entity or device or area
    if named and named.get("name"):
        subject["name"] = named["name"]
    item: dict[str, Any] = {
        "category": (
            "operational" if issue.code in _OPERATIONAL_CODES else "structural"
        ),
        "code": issue.code,
        "severity": "warning",
        "summary": issue.summary,
        "subject": subject,
    }
    topology_item = entity or device or area
    if topology_item:
        item["context"] = {
            "domain": entity["domain"] if entity else None,
            "device_id": entity["device_id"] if entity else (
                device["device_id"] if device else None
            ),
            "area_id": topology_item.get("area_id"),
            "area_name": topology_item.get("area_name"),
            "floor_id": topology_item.get("floor_id"),
            "floor_name": topology_item.get("floor_name"),
        }
    return item


def _device_finding(
    device: dict[str, Any], health: str, affected_entities: int
) -> dict[str, Any]:
    unavailable = health == "unavailable"
    return {
        "category": "operational",
        "code": (
            "device_scope_unavailable" if unavailable else "device_scope_no_state"
        ),
        "severity": "warning",
        "summary": (
            "All runtime-observable entities for this device are unavailable."
            if unavailable
            else "Enabled registry entities for this device have no runtime state."
        ),
        "subject": {
            "type": "device",
            "id": device["device_id"],
            **({"name": device["name"]} if device.get("name") else {}),
        },
        "context": {
            "domain": None,
            "device_id": device["device_id"],
            "area_id": device.get("area_id"),
            "area_name": device.get("area_name"),
            "floor_id": device.get("floor_id"),
            "floor_name": device.get("floor_name"),
            "device_health": health,
            "affected_entities": affected_entities,
        },
    }


def _group_counts(
    context: DiagnosticContext,
    entities: list[dict[str, Any]],
    key: str,
    name_key: str,
    label: str,
) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str | None], list[dict[str, Any]]] = {}
    for entity in entities:
        identifier = entity.get(key)
        if identifier:
            grouped.setdefault((identifier, entity.get(name_key)), []).append(entity)
    results = []
    for (identifier, name), members in grouped.items():
        result = {
            f"{label}_id": identifier,
            "name": name,
            "entities": len(members),
            "unavailable_entities": sum(
                context._health_observation(item) == "unavailable"
                for item in members
            ),
            "no_state_entities": sum(
                context._health_observation(item) == "no_state"
                for item in members
            ),
        }
        if label == "area":
            result["floor_id"] = members[0]["floor_id"]
            result["floor_name"] = members[0]["floor_name"]
        results.append(result)
    return sorted(
        results,
        key=lambda item: (
            (item.get("floor_name") or "").casefold(),
            (item["name"] or "").casefold(),
            item[f"{label}_id"],
        ),
    )


def _domain_counts(
    context: DiagnosticContext, entities: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for entity in entities:
        grouped.setdefault(entity["domain"], []).append(entity)
    return [
        {
            "domain": domain,
            "entities": len(members),
            "unavailable_entities": sum(
                context._health_observation(item) == "unavailable"
                for item in members
            ),
            "no_state_entities": sum(
                context._health_observation(item) == "no_state"
                for item in members
            ),
        }
        for domain, members in sorted(grouped.items())
    ]


def summarize_home_health(
    context: DiagnosticContext,
    *,
    area: str | None,
    floor: str | None,
    domain: str | None,
    limit: int,
) -> dict[str, Any]:
    """Aggregate a bounded health view from one diagnostic context."""

    selected_area = (
        _lookup(
            context.topology.areas,
            area,
            id_key="area_id",
            kind="area",
            source_complete=context.source_complete["area_registry"],
        )
        if area
        else None
    )
    selected_floor = (
        _lookup(
            context.topology.floors,
            floor,
            id_key="floor_id",
            kind="floor",
            source_complete=context.source_complete["floor_registry"],
        )
        if floor
        else None
    )
    scope = HealthScope(selected_area, selected_floor, domain)
    entity_by_id = {
        item["entity_id"]: item for item in context.topology.entities
    }
    device_by_id = {
        item["device_id"]: item for item in context.topology.devices
    }
    area_by_id = {item["area_id"]: item for item in context.topology.areas}

    def entity_matches(entity: dict[str, Any]) -> bool:
        return (
            (selected_area is None or entity["area_id"] == selected_area["area_id"])
            and (
                selected_floor is None
                or entity["floor_id"] == selected_floor["floor_id"]
            )
            and (domain is None or entity["domain"] == domain)
        )

    entities = [item for item in context.topology.entities if entity_matches(item)]
    entity_ids = {item["entity_id"] for item in entities}

    def device_matches(device: dict[str, Any]) -> bool:
        related_matches = any(
            item["entity_id"] in entity_ids
            for item in context.entities_by_device.get(device["device_id"], ())
        )
        if domain is not None:
            return related_matches
        if selected_area is None and selected_floor is None:
            return True
        direct_matches = (
            (selected_area is None or device["area_id"] == selected_area["area_id"])
            and (
                selected_floor is None
                or device["floor_id"] == selected_floor["floor_id"]
            )
        )
        return direct_matches or related_matches

    devices = [item for item in context.topology.devices if device_matches(item)]
    device_ids = {item["device_id"] for item in devices}
    scoped_entities_by_device = {
        device_id: [item for item in entities if item["device_id"] == device_id]
        for device_id in device_ids
    }
    device_health = {
        device_id: context._device_health(related)
        for device_id, related in scoped_entities_by_device.items()
    }

    issues: list[DiagnosticIssue] = []
    for entity in entities:
        issues.extend(context._entity_issues(entity))
    for device in devices:
        issues.extend(context._device_issues(device))
    issues = _deduplicate_issues(issues)

    def issue_matches_scope(issue: DiagnosticIssue) -> bool:
        if issue.subject_type == "entity":
            return issue.subject_id in entity_ids
        if issue.subject_type == "device":
            if issue.subject_id not in device_ids:
                return False
            if issue.code == "missing_referenced_area" and selected_area:
                return issue.related_id == selected_area["area_id"]
            return True
        if issue.subject_type == "area":
            if selected_area:
                return issue.subject_id == selected_area["area_id"]
            if selected_floor:
                area_item = area_by_id.get(issue.subject_id)
                return bool(
                    area_item
                    and area_item["floor_id"] == selected_floor["floor_id"]
                )
            return True
        return False

    issues = [issue for issue in issues if issue_matches_scope(issue)]

    suppressed = 0
    findings: list[dict[str, Any]] = []
    for device in devices:
        health = device_health[device["device_id"]]
        if health in {"unavailable", "no_state"}:
            related_ids = {
                item["entity_id"]
                for item in scoped_entities_by_device[device["device_id"]]
            }
            suppressed_codes = (
                {"entity_unavailable", "entity_no_state"}
                if health == "unavailable"
                else {"entity_no_state"}
            )
            retained = []
            for issue in issues:
                if issue.code in suppressed_codes and issue.subject_id in related_ids:
                    suppressed += 1
                else:
                    retained.append(issue)
            issues = retained
            affected = sum(
                context._health_observation(item) in {"unavailable", "no_state"}
                for item in scoped_entities_by_device[device["device_id"]]
            )
            findings.append(_device_finding(device, health, affected))
    findings.extend(
        _issue_finding(issue, entity_by_id, device_by_id, area_by_id)
        for issue in issues
    )
    findings.sort(key=_finding_sort_key)

    counts = context._entity_counts(entities)
    health_counts = {
        value: sum(item == value for item in device_health.values())
        for value in _DEVICE_HEALTH_VALUES
    }
    structural_count = sum(item["category"] == "structural" for item in findings)
    incomplete = [
        source for source in SOURCE_ORDER if not context.source_complete[source]
    ]
    materially_incomplete = not (
        context.source_complete["states"]
        and context.source_complete["entity_registry"]
        and context.source_complete["device_registry"]
    )
    health_status: Literal["healthy", "attention", "indeterminate"] = (
        "indeterminate"
        if materially_incomplete
        else "attention"
        if findings
        else "healthy"
    )

    areas = _group_counts(
        context, entities, "area_id", "area_name", "area"
    )
    floors = _group_counts(
        context, entities, "floor_id", "floor_name", "floor"
    )
    domains = _domain_counts(context, entities)
    return {
        "entity_scope": DIAGNOSTIC_ENTITY_SCOPE,
        "diagnostic_complete": not incomplete,
        "incomplete_sources": incomplete,
        "scope": scope.as_dict(),
        "health_status": health_status,
        "summary": {
            "entity_counts": counts,
            "device_counts": {"total": len(devices), **health_counts},
            "operational_observations": counts["unavailable"] + counts["no_state"],
            "structural_issues": structural_count,
            "suppressed_entity_findings": suppressed,
        },
        "issue_counts": {"error": 0, "warning": len(findings)},
        "total_findings": len(findings),
        "returned_findings": min(len(findings), limit),
        "findings": findings[:limit],
        "total_areas": len(areas),
        "returned_areas": min(len(areas), limit),
        "areas": areas[:limit],
        "total_floors": len(floors),
        "returned_floors": min(len(floors), limit),
        "floors": floors[:limit],
        "total_domains": len(domains),
        "returned_domains": min(len(domains), limit),
        "domains": domains[:limit],
    }
