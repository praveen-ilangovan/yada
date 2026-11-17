"""Application configuration.

Settings are read from ``YADA_``-prefixed environment variables and from the
``.env`` file at the project root. Environment variables take precedence over
``.env``, and ``.env`` over defaults. The ``.env`` path is absolute, so the
working directory YADA is run from does not change its configuration.

Names in ``.env`` that are not YADA settings are ignored, so the file can be
shared with other tools; a misspelt ``YADA_`` name is ignored too.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
"""The repository root (``src/yada/settings.py`` → root), for a source checkout."""

ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """YADA's settings. No settings are defined yet."""

    model_config = SettingsConfigDict(
        env_prefix="YADA_",
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",  # .env may also hold other tools' variables
        frozen=True,
    )
