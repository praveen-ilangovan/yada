"""Application configuration.

Settings are read from ``YADA_``-prefixed environment variables and from the
``.env`` file at the project root. Environment variables take precedence over
``.env``, and ``.env`` over defaults. The ``.env`` path is absolute, so the
working directory YADA is run from does not change its configuration.

Names in ``.env`` that are not YADA settings are ignored, so the file can be
shared with other tools; a misspelt ``YADA_`` name is ignored too.

Validation never creates directories or files, opens the database, or contacts
a storage service.
"""

from enum import StrEnum
from pathlib import Path
from typing import Any, Self

from pydantic import AnyHttpUrl, AnyUrl, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
"""The repository root (``src/yada/settings.py`` → root), for a source checkout."""

ENV_FILE = PROJECT_ROOT / ".env"

DEFAULT_DATA_DIR = Path("~/.local/share/yada")


class StorageProvider(StrEnum):
    """Where original documents are stored."""

    LOCAL = "local"
    """The local filesystem; ``storage_url`` is a ``file://`` URL."""
    S3 = "s3"
    """S3-compatible object storage (AWS S3, local or hosted MinIO); ``storage_url`` is ``s3://<bucket>[/<prefix>]``."""


def _absolute_data_dir(value: str | Path) -> Path:
    try:
        path = Path(value).expanduser()
    except RuntimeError as error:  # e.g. "~unknown-user/..."
        raise ValueError(f"data_dir {str(value)!r} cannot be expanded: {error}") from error
    if not path.is_absolute():
        raise ValueError(
            f"data_dir must be absolute or start with '~', got {str(value)!r}: "
            "a relative path would depend on the working directory"
        )
    return path.resolve()


def _sqlite_url(path: Path) -> str:
    return URL.create("sqlite", database=str(path)).render_as_string(hide_password=False)


class Settings(BaseSettings):
    """YADA's settings."""

    model_config = SettingsConfigDict(
        env_prefix="YADA_",
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",  # .env may also hold other tools' variables
        frozen=True,
    )

    data_dir: Path = DEFAULT_DATA_DIR
    """Local application data, such as the database. Independent of document storage."""

    database_url: str = ""  # replaced by the derived default before validation
    """SQLAlchemy URL of YADA's database. Defaults to ``sqlite:///<data_dir>/yada.db``;
    must be SQLite with an absolute file path."""

    storage_provider: StorageProvider = StorageProvider.LOCAL

    storage_url: AnyUrl | None = None
    """Where original documents are stored. For ``local`` it defaults to
    ``<data_dir>/documents``; for ``s3`` it is required."""

    storage_endpoint: AnyHttpUrl | None = None
    """Endpoint of an S3-compatible service such as MinIO. When omitted, the S3
    provider resolves its standard endpoint."""

    @field_validator("data_dir", mode="before")
    @classmethod
    def _resolve_data_dir(cls, value: Any) -> Any:
        return _absolute_data_dir(value) if isinstance(value, str | Path) else value

    @field_validator("database_url")
    @classmethod
    def _check_database_url(cls, value: str) -> str:
        try:
            url = make_url(value)
        except ArgumentError as error:
            raise ValueError(f"database_url {value!r} is not a valid database URL") from error
        if url.get_backend_name() != "sqlite":
            raise ValueError(f"database_url must be a sqlite:/// URL, got {url.drivername!r}")
        if not url.database or not Path(url.database).is_absolute():
            raise ValueError(
                f"database_url must name an absolute file path (sqlite:////path/to/yada.db), got {value!r}"
            )
        return value

    @field_validator("storage_url", mode="before")
    @classmethod
    def _require_scheme_separator(cls, value: Any) -> Any:
        # Without this, "file:relative/x" would be parsed as "file:///relative/x".
        if isinstance(value, str) and "://" not in value:
            raise ValueError(f"storage_url must be a URL of the form <scheme>://..., got {value!r}")
        return value

    @model_validator(mode="before")
    @classmethod
    def _default_database_url(cls, data: Any) -> Any:
        if not isinstance(data, dict) or data.get("database_url"):
            return data
        try:
            data_dir = _absolute_data_dir(data.get("data_dir", DEFAULT_DATA_DIR))
        except (TypeError, ValueError):
            return data  # field validation reports the invalid data_dir
        return {**data, "database_url": _sqlite_url(data_dir / "yada.db")}

    @model_validator(mode="before")
    @classmethod
    def _default_local_storage_url(cls, data: Any) -> Any:
        if not isinstance(data, dict) or data.get("storage_url") is not None:
            return data
        if str(data.get("storage_provider", StorageProvider.LOCAL)) != StorageProvider.LOCAL:
            return data
        try:
            data_dir = _absolute_data_dir(data.get("data_dir", DEFAULT_DATA_DIR))
        except (TypeError, ValueError):
            return data  # field validation reports the invalid data_dir
        return {**data, "storage_url": (data_dir / "documents").as_uri()}

    @model_validator(mode="after")
    def _check_storage(self) -> Self:
        url = self.storage_url
        if self.storage_provider is StorageProvider.LOCAL:
            if url is None or url.scheme != "file":
                raise ValueError(f"storage provider 'local' requires a file:// storage_url, got {str(url)!r}")
            if url.host is not None:
                raise ValueError(f"storage_url must be a local path (file:///...), got {str(url)!r}")
            if self.storage_endpoint is not None:
                raise ValueError("storage_endpoint applies only to the 's3' storage provider")
        else:
            if url is None:
                raise ValueError("storage provider 's3' requires storage_url (s3://<bucket>[/<prefix>])")
            if url.scheme != "s3":
                raise ValueError(f"storage provider 's3' requires an s3:// storage_url, got {str(url)!r}")
            if not url.host:
                raise ValueError(f"storage_url must name a bucket (s3://<bucket>), got {str(url)!r}")
        return self
