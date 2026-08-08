import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from .exceptions import HomeAssistantValidationError


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_ENV_FILE = (
    PROJECT_ROOT
    / "config"
    / ".env"
)


@dataclass(frozen=True)
class Settings:
    """Home Assistant connection settings."""

    ha_url: str
    ha_token: str


def load_settings(
    env_file: str | Path | None = None,
) -> Settings:
    """
    Load Home Assistant settings.

    Environment variables take precedence over values loaded
    from the dotenv file.

    HA_ENV_FILE may be used to override the default dotenv path.
    """

    explicit_env_file = os.getenv(
        "HA_ENV_FILE"
    )

    if env_file is not None:
        dotenv_path = Path(env_file)

    elif explicit_env_file:
        dotenv_path = Path(
            explicit_env_file
        ).expanduser()

    else:
        dotenv_path = DEFAULT_ENV_FILE

    if dotenv_path.is_file():
        load_dotenv(
            dotenv_path=dotenv_path,
            override=False,
        )

    ha_url = os.getenv(
        "HA_URL",
        "",
    ).strip().rstrip("/")

    ha_token = os.getenv(
        "HA_TOKEN",
        "",
    ).strip()

    if not ha_url:
        raise HomeAssistantValidationError(
            "HA_URL is not configured"
        )

    if not (
        ha_url.startswith("http://")
        or ha_url.startswith("https://")
    ):
        raise HomeAssistantValidationError(
            "HA_URL must start with "
            "http:// or https://"
        )

    if not ha_token:
        raise HomeAssistantValidationError(
            "HA_TOKEN is not configured"
        )

    return Settings(
        ha_url=ha_url,
        ha_token=ha_token,
    )
