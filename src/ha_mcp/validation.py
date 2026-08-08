import re
from datetime import datetime

from .exceptions import HomeAssistantValidationError


DOMAIN_PATTERN = re.compile(
    r"^[a-z0-9_]+$"
)

ENTITY_ID_PATTERN = re.compile(
    r"^[a-z0-9_]+\.[a-z0-9_]+$"
)


def validate_domain(domain: str) -> str:
    """Validate and normalize a Home Assistant domain."""

    value = domain.strip().lower()

    if not value:
        raise HomeAssistantValidationError(
            "Home Assistant domain cannot be empty"
        )

    if not DOMAIN_PATTERN.fullmatch(value):
        raise HomeAssistantValidationError(
            f"Invalid Home Assistant domain: {domain!r}"
        )

    return value


def validate_entity_id(entity_id: str) -> str:
    """Validate and normalize a Home Assistant entity ID."""

    value = entity_id.strip().lower()

    if not value:
        raise HomeAssistantValidationError(
            "Home Assistant entity_id cannot be empty"
        )

    if not ENTITY_ID_PATTERN.fullmatch(value):
        raise HomeAssistantValidationError(
            f"Invalid Home Assistant entity_id: {entity_id!r}"
        )

    return value


def validate_iso8601(value: str) -> str:
    """Validate an ISO-8601 timestamp."""

    timestamp = value.strip()

    if not timestamp:
        raise HomeAssistantValidationError(
            "Timestamp cannot be empty"
        )

    parse_value = timestamp

    if parse_value.endswith("Z"):
        parse_value = (
            parse_value[:-1]
            + "+00:00"
        )

    try:
        datetime.fromisoformat(parse_value)
    except ValueError as exc:
        raise HomeAssistantValidationError(
            f"Invalid ISO-8601 timestamp: {value!r}"
        ) from exc

    return timestamp


def validate_limit(
    limit: int,
    *,
    maximum: int = 500,
) -> int:
    """Validate a result limit."""

    if isinstance(limit, bool):
        raise HomeAssistantValidationError(
            "Result limit must be an integer"
        )

    if limit < 1:
        raise HomeAssistantValidationError(
            "Result limit must be greater than zero"
        )

    if limit > maximum:
        raise HomeAssistantValidationError(
            f"Result limit cannot exceed {maximum}"
        )

    return limit
