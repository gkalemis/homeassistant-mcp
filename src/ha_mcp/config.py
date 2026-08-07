import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / "config" / ".env"

load_dotenv(ENV_FILE)


@dataclass(frozen=True)
class Settings:
    ha_url: str
    ha_token: str


def load_settings() -> Settings:
    ha_url = os.getenv("HA_URL", "").rstrip("/")
    ha_token = os.getenv("HA_TOKEN", "")

    if not ha_url:
        raise RuntimeError("HA_URL is not configured")

    if not ha_token:
        raise RuntimeError("HA_TOKEN is not configured")

    return Settings(
        ha_url=ha_url,
        ha_token=ha_token,
    )
