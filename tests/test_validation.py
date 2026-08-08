import pytest

from ha_mcp.exceptions import (
    HomeAssistantValidationError,
)
from ha_mcp.validation import (
    validate_domain,
    validate_entity_id,
    validate_iso8601,
    validate_limit,
)


def test_validate_domain() -> None:
    assert (
        validate_domain("Sensor")
        == "sensor"
    )


def test_invalid_domain() -> None:
    with pytest.raises(
        HomeAssistantValidationError
    ):
        validate_domain(
            "bad domain"
        )


def test_validate_entity_id() -> None:
    assert (
        validate_entity_id(
            "Sensor.Temperature"
        )
        == "sensor.temperature"
    )


def test_invalid_entity_id() -> None:
    with pytest.raises(
        HomeAssistantValidationError
    ):
        validate_entity_id(
            "sensor"
        )


def test_validate_iso8601() -> None:
    assert (
        validate_iso8601(
            "2026-08-08T10:00:00+03:00"
        )
        == (
            "2026-08-08T10:00:00+03:00"
        )
    )


def test_validate_iso8601_zulu() -> None:
    assert (
        validate_iso8601(
            "2026-08-08T07:00:00Z"
        )
        == "2026-08-08T07:00:00Z"
    )


def test_invalid_iso8601() -> None:
    with pytest.raises(
        HomeAssistantValidationError
    ):
        validate_iso8601(
            "not-a-date"
        )


def test_validate_limit() -> None:
    assert validate_limit(
        100
    ) == 100


@pytest.mark.parametrize(
    "value",
    [
        0,
        -1,
        501,
    ],
)
def test_invalid_limit(
    value: int,
) -> None:
    with pytest.raises(
        HomeAssistantValidationError
    ):
        validate_limit(
            value
        )
