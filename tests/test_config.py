from pathlib import Path

import pytest

from ha_mcp.config import load_settings
from ha_mcp.exceptions import (
    HomeAssistantValidationError,
)


def test_load_settings_from_env_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(
        "HA_URL",
        raising=False,
    )

    monkeypatch.delenv(
        "HA_TOKEN",
        raising=False,
    )

    env_file = (
        tmp_path
        / ".env"
    )

    env_file.write_text(
        (
            "HA_URL=http://192.168.1.10:8123\n"
            "HA_TOKEN=test-token\n"
        ),
        encoding="utf-8",
    )

    settings = load_settings(
        env_file
    )

    assert settings.ha_url == (
        "http://192.168.1.10:8123"
    )

    assert settings.ha_token == (
        "test-token"
    )


def test_environment_overrides_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_file = (
        tmp_path
        / ".env"
    )

    env_file.write_text(
        (
            "HA_URL=http://old:8123\n"
            "HA_TOKEN=old-token\n"
        ),
        encoding="utf-8",
    )

    monkeypatch.setenv(
        "HA_URL",
        "http://new:8123",
    )

    monkeypatch.setenv(
        "HA_TOKEN",
        "new-token",
    )

    settings = load_settings(
        env_file
    )

    assert settings.ha_url == (
        "http://new:8123"
    )

    assert settings.ha_token == (
        "new-token"
    )


def test_missing_token(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "HA_URL",
        "http://localhost:8123",
    )

    monkeypatch.delenv(
        "HA_TOKEN",
        raising=False,
    )

    with pytest.raises(
        HomeAssistantValidationError
    ):
        load_settings(
            tmp_path
            / "missing.env"
        )
