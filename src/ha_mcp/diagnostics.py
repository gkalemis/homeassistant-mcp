import asyncio
from dataclasses import dataclass
from typing import Any, Literal

from .exceptions import (
    HomeAssistantAPIError,
    HomeAssistantValidationError,
)
from .topology import TopologySnapshot


DIAGNOSTIC_ENTITY_SCOPE = "full_registry_and_current_states"
SOURCE_ORDER = (
    "states",
    "entity_registry",
    "device_registry",
    "area_registry",
    "floor_registry",
    "config_entries",
)
SEVERITY_ORDER = {"error": 0, "warning": 1}


def _text(value: Any) -> str | None:
    if value is None:
        return None
    normalized = str(value).strip()
    return normalized or None


def _registry_entity_id(item: dict[str, Any]) -> str | None:
    return _text(item.get("entity_id") or item.get("ei"))


def _entry_id(item: dict[str, Any]) -> str | None:
    return _text(item.get("entry_id") or item.get("id"))


def _entry_domain(item: dict[str, Any]) -> str | None:
    return _text(item.get("domain") or item.get("handler"))


@dataclass(frozen=True)
class DiagnosticIssue:
    code: str
    severity: Literal["error", "warning"]
    summary: str
    subject_type: Literal["entity", "device", "area"]
    subject_id: str
    related_type: Literal["entity", "device", "area"] | None = None
    related_id: str | None = None

    def key(self) -> tuple[str, str, str, str, str]:
        return (
            self.code,
            self.subject_type,
            self.subject_id,
            self.related_type or "",
            self.related_id or "",
        )

    def sort_key(self) -> tuple[int, str, str, str, str, str]:
        return (
            SEVERITY_ORDER[self.severity],
            self.code,
            self.subject_type,
            self.subject_id,
            self.related_type or "",
            self.related_id or "",
        )

    def as_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "code": self.code,
            "severity": self.severity,
            "summary": self.summary,
            "subject": {
                "type": self.subject_type,
                "id": self.subject_id,
            },
        }
        if self.related_type and self.related_id:
            result["related"] = {
                "type": self.related_type,
                "id": self.related_id,
            }
        return result


def _deduplicate_issues(
    issues: list[DiagnosticIssue],
) -> list[DiagnosticIssue]:
    unique = {issue.key(): issue for issue in issues}
    return sorted(unique.values(), key=DiagnosticIssue.sort_key)


@dataclass(frozen=True)
class DiagnosticContext:
    """One partial-tolerant, normalized diagnostic topology load."""

    topology: TopologySnapshot
    source_complete: dict[str, bool]
    registry_by_id: dict[str, dict[str, Any]]
    device_raw_by_id: dict[str, dict[str, Any]]
    area_raw_by_id: dict[str, dict[str, Any]]
    floor_ids: frozenset[str]
    entry_by_id: dict[str, dict[str, Any]]
    entities_by_device: dict[str, tuple[dict[str, Any], ...]]
    entities_by_area: dict[str, tuple[dict[str, Any], ...]]
    devices_by_area: dict[str, tuple[dict[str, Any], ...]]

    @classmethod
    async def from_client(cls, client: Any) -> "DiagnosticContext":
        results = await asyncio.gather(
            client.states(limit=None),
            client.entity_registry(),
            client.device_registry(),
            client.area_registry(),
            client.floor_registry(),
            client.config_entries(),
            return_exceptions=True,
        )

        loaded: dict[str, list[dict[str, Any]]] = {}
        complete: dict[str, bool] = {}
        for source, result in zip(SOURCE_ORDER, results, strict=True):
            if isinstance(result, asyncio.CancelledError):
                raise result
            if isinstance(result, BaseException):
                loaded[source] = []
                complete[source] = False
            else:
                loaded[source] = result
                complete[source] = True

        topology = TopologySnapshot.build(
            states=loaded["states"],
            registry_entities=loaded["entity_registry"],
            devices=loaded["device_registry"],
            areas=loaded["area_registry"],
            floors=loaded["floor_registry"],
            config_entries=loaded["config_entries"],
        )
        registry_by_id = {
            entity_id: item
            for item in loaded["entity_registry"]
            if (entity_id := _registry_entity_id(item)) is not None
        }
        device_raw_by_id = {
            str(item["id"]): item
            for item in loaded["device_registry"]
            if item.get("id") is not None
        }
        area_raw_by_id = {
            str(item["area_id"]): item
            for item in loaded["area_registry"]
            if item.get("area_id") is not None
        }
        floor_ids = frozenset(
            str(item["floor_id"])
            for item in loaded["floor_registry"]
            if item.get("floor_id") is not None
        )
        entry_by_id = {
            entry_id: item
            for item in loaded["config_entries"]
            if (entry_id := _entry_id(item)) is not None
        }

        entities_by_device_lists: dict[str, list[dict[str, Any]]] = {}
        entities_by_area_lists: dict[str, list[dict[str, Any]]] = {}
        for entity in topology.entities:
            if entity["device_id"]:
                entities_by_device_lists.setdefault(
                    entity["device_id"], []
                ).append(entity)
            if entity["area_id"]:
                entities_by_area_lists.setdefault(
                    entity["area_id"], []
                ).append(entity)
        devices_by_area_lists: dict[str, list[dict[str, Any]]] = {}
        for device in topology.devices:
            if device["area_id"]:
                devices_by_area_lists.setdefault(
                    device["area_id"], []
                ).append(device)

        return cls(
            topology=topology,
            source_complete=complete,
            registry_by_id=registry_by_id,
            device_raw_by_id=device_raw_by_id,
            area_raw_by_id=area_raw_by_id,
            floor_ids=floor_ids,
            entry_by_id=entry_by_id,
            entities_by_device={
                key: tuple(value)
                for key, value in entities_by_device_lists.items()
            },
            entities_by_area={
                key: tuple(value)
                for key, value in entities_by_area_lists.items()
            },
            devices_by_area={
                key: tuple(value)
                for key, value in devices_by_area_lists.items()
            },
        )

    def _base_response(self) -> dict[str, Any]:
        incomplete = [
            source
            for source in SOURCE_ORDER
            if not self.source_complete[source]
        ]
        return {
            "entity_scope": DIAGNOSTIC_ENTITY_SCOPE,
            "diagnostic_complete": not incomplete,
            "incomplete_sources": incomplete,
        }

    def _registry_status(self, entity_id: str) -> str:
        registry = self.registry_by_id.get(entity_id)
        if registry is None:
            return (
                "absent"
                if self.source_complete["entity_registry"]
                else "indeterminate"
            )
        return "disabled" if registry.get("disabled_by") is not None else "enabled"

    def _availability(self, entity: dict[str, Any]) -> str:
        if not self.source_complete["states"]:
            return "indeterminate"
        return entity["availability"]

    def _entity_projection(self, entity: dict[str, Any]) -> dict[str, Any]:
        return {
            "entity_id": entity["entity_id"],
            "name": entity["name"],
            "domain": entity["domain"],
            "state": entity["state"] if self.source_complete["states"] else None,
            "availability": self._availability(entity),
            "registry_status": self._registry_status(entity["entity_id"]),
            "platform": entity["platform"],
            "device_id": entity["device_id"],
            "device_name": entity["device_name"],
            "area_id": entity["area_id"],
            "area_name": entity["area_name"],
            "area_source": entity["area_source"],
            "floor_id": entity["floor_id"],
            "floor_name": entity["floor_name"],
        }

    def _device_projection(self, device: dict[str, Any]) -> dict[str, Any]:
        related = self.entities_by_device.get(device["device_id"], ())
        return {
            "device_id": device["device_id"],
            "name": device["name"],
            "manufacturer": device["manufacturer"],
            "model": device["model"],
            "aggregate_health": self._device_health(related),
            "area_id": device["area_id"],
            "area_name": device["area_name"],
            "floor_id": device["floor_id"],
            "floor_name": device["floor_name"],
        }

    @staticmethod
    def _area_projection(area: dict[str, Any]) -> dict[str, Any]:
        return {
            "area_id": area["area_id"],
            "name": area["name"],
            "floor_id": area["floor_id"],
            "floor_name": area["floor_name"],
        }

    def _eligible_entities(
        self, entities: tuple[dict[str, Any], ...] | list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        return [
            entity
            for entity in entities
            if self._registry_status(entity["entity_id"]) != "disabled"
        ]

    def _entity_counts(
        self, entities: tuple[dict[str, Any], ...] | list[dict[str, Any]]
    ) -> dict[str, int]:
        eligible = self._eligible_entities(entities)
        statuses = [self._registry_status(item["entity_id"]) for item in entities]
        availability = [self._availability(item) for item in eligible]
        return {
            "total": len(entities),
            "enabled": statuses.count("enabled") + statuses.count("absent"),
            "disabled": statuses.count("disabled"),
            "runtime_only": statuses.count("absent"),
            "indeterminate_registry": statuses.count("indeterminate"),
            "available": availability.count("available"),
            "unavailable": availability.count("unavailable"),
            "no_state": availability.count("no_state"),
            "indeterminate": availability.count("indeterminate"),
        }

    def _device_health(
        self, entities: tuple[dict[str, Any], ...] | list[dict[str, Any]]
    ) -> str:
        if not (
            self.source_complete["states"]
            and self.source_complete["entity_registry"]
        ):
            return "indeterminate"
        eligible = self._eligible_entities(entities)
        if not eligible:
            return "empty"
        availability = [self._availability(item) for item in eligible]
        available = availability.count("available")
        unavailable = availability.count("unavailable")
        no_state = availability.count("no_state")
        if available and not unavailable and not no_state:
            return "healthy"
        if available:
            return "partial"
        if unavailable:
            return "unavailable"
        return "no_state"

    @staticmethod
    def _domain_counts(
        entities: tuple[dict[str, Any], ...] | list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        counts: dict[str, int] = {}
        for entity in entities:
            counts[entity["domain"]] = counts.get(entity["domain"], 0) + 1
        return [
            {"domain": domain, "entities": count}
            for domain, count in sorted(counts.items())
        ]

    def _config_entry_context(
        self, device_id: str
    ) -> tuple[dict[str, int], list[str]]:
        raw = self.device_raw_by_id.get(device_id, {})
        entry_ids = raw.get("config_entries", [])
        if not isinstance(entry_ids, list):
            entry_ids = []
        normalized_ids = {str(entry_id) for entry_id in entry_ids}
        if not self.source_complete["config_entries"]:
            return (
                {
                    "referenced": len(normalized_ids),
                    "resolved": 0,
                    "unresolved": 0,
                    "indeterminate": len(normalized_ids),
                },
                [],
            )
        resolved = normalized_ids & self.entry_by_id.keys()
        domains = sorted(
            {
                domain
                for entry_id in resolved
                if (domain := _entry_domain(self.entry_by_id[entry_id])) is not None
            }
        )
        return (
            {
                "referenced": len(normalized_ids),
                "resolved": len(resolved),
                "unresolved": len(normalized_ids - resolved),
                "indeterminate": 0,
            },
            domains,
        )

    def _entity_issues(self, entity: dict[str, Any]) -> list[DiagnosticIssue]:
        entity_id = entity["entity_id"]
        issues: list[DiagnosticIssue] = []
        registry_status = self._registry_status(entity_id)
        availability = self._availability(entity)
        if registry_status != "disabled" and availability == "unavailable":
            issues.append(
                DiagnosticIssue(
                    "entity_unavailable",
                    "warning",
                    "Entity currently reports unavailable.",
                    "entity",
                    entity_id,
                )
            )
        if registry_status == "enabled" and availability == "no_state":
            issues.append(
                DiagnosticIssue(
                    "entity_no_state",
                    "warning",
                    "Enabled registry entity has no current runtime state.",
                    "entity",
                    entity_id,
                )
            )

        device_id = entity["device_id"]
        if (
            device_id
            and self.source_complete["device_registry"]
            and device_id not in self.device_raw_by_id
        ):
            issues.append(
                DiagnosticIssue(
                    "missing_referenced_device",
                    "warning",
                    "Entity references a device absent from the device registry.",
                    "entity",
                    entity_id,
                    "device",
                    device_id,
                )
            )

        area_id = entity["area_id"]
        if (
            area_id
            and self.source_complete["area_registry"]
            and area_id not in self.area_raw_by_id
        ):
            subject_type: Literal["entity", "device"] = (
                "device"
                if entity["area_source"] == "device" and device_id
                else "entity"
            )
            subject_id = device_id if subject_type == "device" else entity_id
            summary = (
                "Device references an area absent from the area registry."
                if subject_type == "device"
                else "Entity references an area absent from the area registry."
            )
            issues.append(
                DiagnosticIssue(
                    "missing_referenced_area",
                    "warning",
                    summary,
                    subject_type,
                    subject_id,
                    "area",
                    area_id,
                )
            )
        if area_id and area_id in self.area_raw_by_id:
            floor_id = _text(self.area_raw_by_id[area_id].get("floor_id"))
            if (
                floor_id
                and self.source_complete["floor_registry"]
                and floor_id not in self.floor_ids
            ):
                issues.append(
                    DiagnosticIssue(
                        "missing_referenced_floor",
                        "warning",
                        "Area references a floor absent from the floor registry.",
                        "area",
                        area_id,
                    )
                )
        return issues

    def _device_issues(self, device: dict[str, Any]) -> list[DiagnosticIssue]:
        device_id = device["device_id"]
        issues: list[DiagnosticIssue] = []
        area_id = device["area_id"]
        if (
            area_id
            and self.source_complete["area_registry"]
            and area_id not in self.area_raw_by_id
        ):
            issues.append(
                DiagnosticIssue(
                    "missing_referenced_area",
                    "warning",
                    "Device references an area absent from the area registry.",
                    "device",
                    device_id,
                    "area",
                    area_id,
                )
            )
        if area_id and area_id in self.area_raw_by_id:
            floor_id = _text(self.area_raw_by_id[area_id].get("floor_id"))
            if (
                floor_id
                and self.source_complete["floor_registry"]
                and floor_id not in self.floor_ids
            ):
                issues.append(
                    DiagnosticIssue(
                        "missing_referenced_floor",
                        "warning",
                        "Area references a floor absent from the floor registry.",
                        "area",
                        area_id,
                    )
                )
        if self.source_complete["config_entries"]:
            counts, _ = self._config_entry_context(device_id)
            if counts["unresolved"]:
                issues.append(
                    DiagnosticIssue(
                        "unresolved_config_entry_reference",
                        "warning",
                        "Device references one or more unavailable "
                        "configuration entries.",
                        "device",
                        device_id,
                    )
                )
        return issues

    @staticmethod
    def _issues_response(
        issues: list[DiagnosticIssue], limit: int
    ) -> dict[str, Any]:
        issues = _deduplicate_issues(issues)
        return {
            "total_issues": len(issues),
            "returned_issues": min(len(issues), limit),
            "issue_counts": {
                "error": sum(issue.severity == "error" for issue in issues),
                "warning": sum(issue.severity == "warning" for issue in issues),
            },
            "issues": [issue.as_dict() for issue in issues[:limit]],
        }

    def _find_entity(self, entity_id: str) -> dict[str, Any]:
        entity = next(
            (item for item in self.topology.entities if item["entity_id"] == entity_id),
            None,
        )
        if entity is not None:
            return entity
        if not (
            self.source_complete["states"]
            and self.source_complete["entity_registry"]
        ):
            raise HomeAssistantAPIError(
                "Unable to determine entity presence from incomplete diagnostic sources"
            )
        raise HomeAssistantValidationError(
            f"Home Assistant entity not found: {entity_id!r}"
        )

    def _find_device(self, query: str) -> dict[str, Any]:
        exact = next(
            (item for item in self.topology.devices if item["device_id"] == query),
            None,
        )
        if exact is not None:
            return exact
        matches = [
            item
            for item in self.topology.devices
            if (item["name"] or "").casefold() == query.casefold()
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise HomeAssistantValidationError(
                "Multiple Home Assistant devices have that name; use device_id"
            )
        if not self.source_complete["device_registry"]:
            raise HomeAssistantAPIError(
                "Unable to determine device presence from incomplete diagnostic sources"
            )
        raise HomeAssistantValidationError(
            f"Home Assistant device not found: {query!r}"
        )

    def _find_area(self, query: str) -> dict[str, Any]:
        exact = next(
            (item for item in self.topology.areas if item["area_id"] == query),
            None,
        )
        if exact is not None:
            return exact
        matches = [
            item
            for item in self.topology.areas
            if (item["name"] or "").casefold() == query.casefold()
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise HomeAssistantValidationError(
                "Multiple Home Assistant areas have that name; use area_id"
            )
        if not self.source_complete["area_registry"]:
            raise HomeAssistantAPIError(
                "Unable to determine area presence from incomplete diagnostic sources"
            )
        raise HomeAssistantValidationError(
            f"Home Assistant area not found: {query!r}"
        )

    def diagnose_entity(self, entity_id: str, limit: int) -> dict[str, Any]:
        entity = self._find_entity(entity_id)
        device = next(
            (
                item
                for item in self.topology.devices
                if item["device_id"] == entity["device_id"]
            ),
            None,
        )
        related = list(self.entities_by_device.get(entity["device_id"], ()))
        related = [item for item in related if item["entity_id"] != entity_id]
        integrations = list(entity["integrations"])
        issues = self._entity_issues(entity)
        if device is not None:
            issues.extend(self._device_issues(device))
        return {
            **self._base_response(),
            "entity": self._entity_projection(entity),
            "device": self._device_projection(device) if device else None,
            "total_integrations": len(integrations),
            "returned_integrations": min(len(integrations), limit),
            "integrations": integrations[:limit],
            "total_related_entities": len(related),
            "returned_related_entities": min(len(related), limit),
            "related_entities": [
                self._entity_projection(item) for item in related[:limit]
            ],
            **self._issues_response(issues, limit),
        }

    def diagnose_device(self, query: str, limit: int) -> dict[str, Any]:
        device = self._find_device(query)
        entities = list(self.entities_by_device.get(device["device_id"], ()))
        domains = self._domain_counts(entities)
        config_counts, integrations = self._config_entry_context(
            device["device_id"]
        )
        issues = self._device_issues(device)
        for entity in entities:
            issues.extend(self._entity_issues(entity))
        return {
            **self._base_response(),
            "device": self._device_projection(device),
            "config_entry_counts": config_counts,
            "entity_counts": self._entity_counts(entities),
            "total_integrations": len(integrations),
            "returned_integrations": min(len(integrations), limit),
            "integrations": integrations[:limit],
            "total_domains": len(domains),
            "returned_domains": min(len(domains), limit),
            "domains": domains[:limit],
            "total_entities": len(entities),
            "returned_entities": min(len(entities), limit),
            "entities": [self._entity_projection(item) for item in entities[:limit]],
            **self._issues_response(issues, limit),
        }

    def diagnose_area(self, query: str, limit: int) -> dict[str, Any]:
        area = self._find_area(query)
        entities = list(self.entities_by_area.get(area["area_id"], ()))
        devices = list(self.devices_by_area.get(area["area_id"], ()))
        domains = self._domain_counts(entities)
        issues: list[DiagnosticIssue] = []
        floor_id = area["floor_id"]
        if (
            floor_id
            and self.source_complete["floor_registry"]
            and floor_id not in self.floor_ids
        ):
            issues.append(
                DiagnosticIssue(
                    "missing_referenced_floor",
                    "warning",
                    "Area references a floor absent from the floor registry.",
                    "area",
                    area["area_id"],
                )
            )
        for device in devices:
            issues.extend(self._device_issues(device))
        for entity in entities:
            issues.extend(self._entity_issues(entity))
        return {
            **self._base_response(),
            "area": self._area_projection(area),
            "entity_counts": self._entity_counts(entities),
            "device_counts": {"total": len(devices)},
            "total_domains": len(domains),
            "returned_domains": min(len(domains), limit),
            "domains": domains[:limit],
            "total_devices": len(devices),
            "returned_devices": min(len(devices), limit),
            "devices": [self._device_projection(item) for item in devices[:limit]],
            "total_entities": len(entities),
            "returned_entities": min(len(entities), limit),
            "entities": [self._entity_projection(item) for item in entities[:limit]],
            **self._issues_response(issues, limit),
        }
