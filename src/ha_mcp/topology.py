import asyncio
from dataclasses import dataclass
from typing import Any


ENTITY_SCOPE = "enabled_registry_and_current_states"


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _matches(value: str | None, query: str | None) -> bool:
    return query is None or (
        value is not None and query.casefold() in value.casefold()
    )


def _registry_entity_id(entity: dict[str, Any]) -> str | None:
    return _text(entity.get("ei") or entity.get("entity_id"))


def _registry_device_id(entity: dict[str, Any]) -> str | None:
    return _text(entity.get("di") or entity.get("device_id"))


def _registry_area_id(entity: dict[str, Any]) -> str | None:
    return _text(entity.get("ai") or entity.get("area_id"))


def _registry_platform(entity: dict[str, Any]) -> str | None:
    return _text(entity.get("pl") or entity.get("platform"))


def _registry_name(entity: dict[str, Any]) -> str | None:
    return _text(
        entity.get("en")
        or entity.get("name")
        or entity.get("original_name")
    )


def _entry_id(entry: dict[str, Any]) -> str | None:
    return _text(entry.get("entry_id") or entry.get("id"))


def _entry_domain(entry: dict[str, Any]) -> str | None:
    return _text(entry.get("domain") or entry.get("handler"))


@dataclass(frozen=True)
class TopologySnapshot:
    """Normalized, compact, read-only Home Assistant topology."""

    entities: tuple[dict[str, Any], ...]
    registry_entities: tuple[dict[str, Any], ...]
    devices: tuple[dict[str, Any], ...]
    areas: tuple[dict[str, Any], ...]
    floors: tuple[dict[str, Any], ...]
    integrations: tuple[dict[str, Any], ...]
    raw_areas: tuple[dict[str, Any], ...]
    raw_floors: tuple[dict[str, Any], ...]

    @classmethod
    async def from_client(cls, client: Any) -> "TopologySnapshot":
        (
            states,
            entity_registry,
            devices,
            areas,
            floors,
            config_entries,
        ) = await asyncio.gather(
            client.states(limit=None),
            client.entity_registry_for_display(),
            client.device_registry(),
            client.area_registry(),
            client.floor_registry(),
            client.config_entries(),
        )
        return cls.build(
            states=states,
            registry_entities=entity_registry.get("entities", []),
            devices=devices,
            areas=areas,
            floors=floors,
            config_entries=config_entries,
        )

    @classmethod
    def build(
        cls,
        *,
        states: list[dict[str, Any]],
        registry_entities: list[dict[str, Any]],
        devices: list[dict[str, Any]],
        areas: list[dict[str, Any]],
        floors: list[dict[str, Any]],
        config_entries: list[dict[str, Any]],
    ) -> "TopologySnapshot":
        floor_by_id = {
            str(item["floor_id"]): item
            for item in floors
            if item.get("floor_id") is not None
        }
        area_by_id = {
            str(item["area_id"]): item
            for item in areas
            if item.get("area_id") is not None
        }
        device_by_id = {
            str(item["id"]): item
            for item in devices
            if item.get("id") is not None
        }
        entry_by_id = {
            entry_id: item
            for item in config_entries
            if (entry_id := _entry_id(item)) is not None
        }
        state_by_id = {
            str(item["entity_id"]): item
            for item in states
            if item.get("entity_id") is not None
        }
        registry_by_id = {
            entity_id: item
            for item in registry_entities
            if (entity_id := _registry_entity_id(item)) is not None
        }

        normalized_floors = tuple(
            sorted(
                (
                    {
                        "floor_id": str(item["floor_id"]),
                        "name": _text(item.get("name")),
                    }
                    for item in floors
                    if item.get("floor_id") is not None
                ),
                key=lambda item: (
                    (item["name"] or "").casefold(), item["floor_id"]
                ),
            )
        )

        normalized_areas: list[dict[str, Any]] = []
        for item in areas:
            area_id = _text(item.get("area_id"))
            if area_id is None:
                continue
            floor_id = _text(item.get("floor_id"))
            floor = floor_by_id.get(floor_id) if floor_id else None
            normalized_areas.append(
                {
                    "area_id": area_id,
                    "name": _text(item.get("name")),
                    "floor_id": floor_id,
                    "floor_name": _text(floor.get("name")) if floor else None,
                }
            )
        normalized_areas.sort(
            key=lambda item: (
                (item["floor_name"] or "").casefold(),
                (item["name"] or "").casefold(),
                item["area_id"],
            )
        )

        normalized_entities: list[dict[str, Any]] = []
        all_entity_ids = set(registry_by_id) | set(state_by_id)
        for entity_id in all_entity_ids:
            registry = registry_by_id.get(entity_id)
            state = state_by_id.get(entity_id)
            device_id = _registry_device_id(registry) if registry else None
            device = device_by_id.get(device_id) if device_id else None
            direct_area_id = _registry_area_id(registry) if registry else None
            device_area_id = _text(device.get("area_id")) if device else None
            area_id = direct_area_id or device_area_id
            area_source = (
                "entity" if direct_area_id else "device" if device_area_id else None
            )
            area = area_by_id.get(area_id) if area_id else None
            floor_id = _text(area.get("floor_id")) if area else None
            floor = floor_by_id.get(floor_id) if floor_id else None
            state_value = _text(state.get("state")) if state else None
            availability = (
                "no_state"
                if state is None
                else "unavailable"
                if state_value == "unavailable"
                else "available"
            )
            attributes = state.get("attributes", {}) if state else {}
            if not isinstance(attributes, dict):
                attributes = {}
            platform = _registry_platform(registry) if registry else None
            device_entry_ids = device.get("config_entries", []) if device else []
            if not isinstance(device_entry_ids, list):
                device_entry_ids = []
            integration_domains = {
                domain
                for entry_id in device_entry_ids
                if (entry := entry_by_id.get(str(entry_id))) is not None
                if (domain := _entry_domain(entry)) is not None
            }
            if platform:
                integration_domains.add(platform)
            normalized_entities.append(
                {
                    "entity_id": entity_id,
                    "name": (
                        _registry_name(registry) if registry else None
                    )
                    or _text(attributes.get("friendly_name")),
                    "domain": entity_id.partition(".")[0],
                    "state": state_value,
                    "availability": availability,
                    "device_id": device_id,
                    "device_name": _text(device.get("name_by_user"))
                    or _text(device.get("name")) if device else None,
                    "area_id": area_id,
                    "area_name": _text(area.get("name")) if area else None,
                    "area_source": area_source,
                    "floor_id": floor_id,
                    "floor_name": _text(floor.get("name")) if floor else None,
                    "platform": platform,
                    "integrations": sorted(integration_domains),
                    "registry_present": registry is not None,
                }
            )
        normalized_entities.sort(key=lambda item: item["entity_id"])

        entities_by_device: dict[str, list[dict[str, Any]]] = {}
        for entity in normalized_entities:
            if entity["device_id"]:
                entities_by_device.setdefault(entity["device_id"], []).append(entity)

        normalized_devices: list[dict[str, Any]] = []
        for item in devices:
            device_id = _text(item.get("id"))
            if device_id is None:
                continue
            area_id = _text(item.get("area_id"))
            area = area_by_id.get(area_id) if area_id else None
            floor_id = _text(area.get("floor_id")) if area else None
            floor = floor_by_id.get(floor_id) if floor_id else None
            associated = entities_by_device.get(device_id, [])
            unavailable = sum(
                entity["availability"] == "unavailable" for entity in associated
            )
            no_state = sum(
                entity["availability"] == "no_state" for entity in associated
            )
            available = len(associated) - unavailable - no_state
            if available:
                availability = "available"
            elif unavailable:
                availability = "unavailable"
            else:
                availability = "no_state"
            entry_ids = item.get("config_entries", [])
            if not isinstance(entry_ids, list):
                entry_ids = []
            integration_domains = sorted(
                {
                    domain
                    for entry_id in entry_ids
                    if (entry := entry_by_id.get(str(entry_id))) is not None
                    if (domain := _entry_domain(entry)) is not None
                }
            )
            normalized_devices.append(
                {
                    "device_id": device_id,
                    "name": _text(item.get("name_by_user"))
                    or _text(item.get("name")),
                    "manufacturer": _text(item.get("manufacturer")),
                    "model": _text(item.get("model")),
                    "area_id": area_id,
                    "area_name": _text(area.get("name")) if area else None,
                    "floor_id": floor_id,
                    "floor_name": _text(floor.get("name")) if floor else None,
                    "integrations": integration_domains,
                    "availability": availability,
                    "total_entities": len(associated),
                    "available_entities": available,
                    "unavailable_entities": unavailable,
                    "no_state_entities": no_state,
                }
            )
        normalized_devices.sort(
            key=lambda item: (
                (item["name"] or "").casefold(), item["device_id"]
            )
        )

        integration_counts: dict[tuple[str, str | None], dict[str, Any]] = {}
        integration_entry_ids: dict[tuple[str, str | None], set[str]] = {}
        for entry in config_entries:
            domain = _entry_domain(entry)
            if domain is None:
                continue
            title = _text(entry.get("title"))
            key = (domain, title)
            integration_counts.setdefault(
                key,
                {"domain": domain, "title": title, "config_entries": 0},
            )["config_entries"] += 1
            entry_id = _entry_id(entry)
            if entry_id is not None:
                integration_entry_ids.setdefault(key, set()).add(entry_id)
        configured_domains = {
            item["domain"] for item in integration_counts.values()
        }
        platform_domains = {
            entity["platform"]
            for entity in normalized_entities
            if entity["platform"] is not None
        }
        for domain in platform_domains - configured_domains:
            key = (domain, None)
            integration_counts[key] = {
                "domain": domain,
                "title": None,
                "config_entries": 0,
            }
            integration_entry_ids[key] = set()
        raw_device_entries = {
            str(item["id"]): {
                str(entry_id)
                for entry_id in item.get("config_entries", [])
            }
            for item in devices
            if item.get("id") is not None
            and isinstance(item.get("config_entries", []), list)
        }
        for key, integration in integration_counts.items():
            domain = integration["domain"]
            entry_ids = integration_entry_ids.get(key, set())
            matched_device_ids = {
                device_id
                for device_id, device_entries in raw_device_entries.items()
                if device_entries & entry_ids
            }
            if not entry_ids:
                matched_device_ids = {
                    device["device_id"]
                    for device in normalized_devices
                    if domain in device["integrations"]
                }
            integration["devices"] = len(matched_device_ids)
            integration["entities"] = sum(
                entity["device_id"] in matched_device_ids
                or (
                    not entry_ids
                    and entity["platform"] == domain
                )
                for entity in normalized_entities
            )
        normalized_integrations = tuple(
            sorted(
                integration_counts.values(),
                key=lambda item: (
                    item["domain"].casefold(), (item["title"] or "").casefold()
                ),
            )
        )

        return cls(
            entities=tuple(normalized_entities),
            registry_entities=tuple(registry_entities),
            devices=tuple(normalized_devices),
            areas=tuple(normalized_areas),
            floors=normalized_floors,
            integrations=normalized_integrations,
            raw_areas=tuple(areas),
            raw_floors=tuple(floors),
        )

    def search_entities(
        self,
        *,
        text: str | None = None,
        domain: str | None = None,
        device: str | None = None,
        area: str | None = None,
        floor: str | None = None,
        integration: str | None = None,
        state: str | None = None,
        availability: str | None = None,
    ) -> list[dict[str, Any]]:
        def matches(entity: dict[str, Any]) -> bool:
            text_match = text is None or any(
                _matches(entity.get(key), text)
                for key in ("entity_id", "name")
            )
            device_match = device is None or any(
                _matches(entity.get(key), device)
                for key in ("device_id", "device_name")
            )
            integration_match = integration is None or any(
                _matches(value, integration) for value in entity["integrations"]
            )
            return (
                text_match
                and (
                    domain is None
                    or entity["domain"].casefold() == domain.casefold()
                )
                and device_match
                and (
                    area is None
                    or _matches(entity["area_id"], area)
                    or _matches(entity["area_name"], area)
                )
                and (
                    floor is None
                    or _matches(entity["floor_id"], floor)
                    or _matches(entity["floor_name"], floor)
                )
                and integration_match
                and (state is None or entity["state"] == state)
                and (
                    availability is None
                    or entity["availability"] == availability
                )
            )

        return [entity for entity in self.entities if matches(entity)]

    def search_devices(
        self,
        *,
        text: str | None = None,
        area: str | None = None,
        floor: str | None = None,
        integration: str | None = None,
        availability: str | None = None,
    ) -> list[dict[str, Any]]:
        def matches(device: dict[str, Any]) -> bool:
            return (
                (
                    text is None
                    or _matches(device["device_id"], text)
                    or _matches(device["name"], text)
                )
                and (
                    area is None
                    or _matches(device["area_id"], area)
                    or _matches(device["area_name"], area)
                )
                and (
                    floor is None
                    or _matches(device["floor_id"], floor)
                    or _matches(device["floor_name"], floor)
                )
                and (
                    integration is None
                    or any(
                        _matches(value, integration)
                        for value in device["integrations"]
                    )
                )
                and (
                    availability is None
                    or device["availability"] == availability
                )
            )

        return [device for device in self.devices if matches(device)]

    def find_registry_entities_by_area(
        self, area_name: str
    ) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
        area = next(
            (
                item
                for item in self.areas
                if (item["name"] or "").casefold() == area_name.casefold()
            ),
            None,
        )
        if area is None:
            return None, []
        raw_area = next(
            (
                item
                for item in self.raw_areas
                if _text(item.get("area_id")) == area["area_id"]
            ),
            area,
        )
        normalized = {
            entity["entity_id"]: entity
            for entity in self.entities
            if entity["registry_present"]
        }
        matches = []
        for raw in self.registry_entities:
            entity_id = _registry_entity_id(raw)
            entity = normalized.get(entity_id) if entity_id else None
            if entity and entity["area_id"] == area["area_id"]:
                matches.append(
                    {
                        **raw,
                        "resolved_area_id": entity["area_id"],
                        "area_source": entity["area_source"],
                    }
                )
        matches.sort(key=lambda item: _registry_entity_id(item) or "")
        return raw_area, matches

    def find_registry_entities_by_floor(
        self, floor_name: str
    ) -> tuple[dict[str, Any] | None, list[dict[str, Any]], list[dict[str, Any]]]:
        floor = next(
            (
                item
                for item in self.floors
                if (item["name"] or "").casefold() == floor_name.casefold()
            ),
            None,
        )
        if floor is None:
            return None, [], []
        raw_floor = next(
            (
                item
                for item in self.raw_floors
                if _text(item.get("floor_id")) == floor["floor_id"]
            ),
            floor,
        )
        floor_areas = [
            area for area in self.areas if area["floor_id"] == floor["floor_id"]
        ]
        raw_area_by_id = {
            area_id: raw
            for raw in self.raw_areas
            if (area_id := _text(raw.get("area_id"))) is not None
        }
        raw_floor_areas = [
            raw_area_by_id.get(area["area_id"], area)
            for area in floor_areas
        ]
        area_ids = {area["area_id"] for area in floor_areas}
        normalized = {
            entity["entity_id"]: entity
            for entity in self.entities
            if entity["registry_present"]
        }
        matches = []
        for raw in self.registry_entities:
            entity_id = _registry_entity_id(raw)
            entity = normalized.get(entity_id) if entity_id else None
            if entity and entity["area_id"] in area_ids:
                matches.append(
                    {
                        **raw,
                        "resolved_area_id": entity["area_id"],
                        "area_source": entity["area_source"],
                        "resolved_floor_id": floor["floor_id"],
                    }
                )
        matches.sort(key=lambda item: _registry_entity_id(item) or "")
        return raw_floor, raw_floor_areas, matches
