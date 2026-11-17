"""YADA's configuration: defaults, sources, derived storage location and our validation rules."""

import os
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from yada.settings import Settings, StorageProvider


@pytest.fixture(autouse=True)
def home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Isolate each test from the caller's YADA_ variables and home directory."""
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    home = (tmp_path / "home").resolve()
    monkeypatch.setenv("HOME", str(home))
    return home


def load(**values: Any) -> Settings:
    """Settings from keyword values and the environment, without any .env file."""
    return Settings(_env_file=None, **values)


def test_defaults(home: Path) -> None:
    settings = load()

    assert settings.data_dir == home / ".local/share/yada"
    assert settings.database_url == f"sqlite:///{home}/.local/share/yada/yada.db"
    assert settings.storage_provider is StorageProvider.LOCAL
    assert str(settings.storage_url) == (home / ".local/share/yada/documents").as_uri()
    assert settings.storage_endpoint is None


def test_env_file_is_loaded_and_environment_overrides_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "YADA_STORAGE_PROVIDER=s3\nYADA_STORAGE_URL=s3://from-dotenv\nYADA_STORAGE_ENDPOINT=http://localhost:9000\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("YADA_STORAGE_URL", "s3://from-environment")

    settings = Settings(_env_file=env_file)

    assert settings.storage_provider is StorageProvider.S3  # only in .env
    assert str(settings.storage_url) == "s3://from-environment"  # environment wins
    assert settings.storage_endpoint is not None and settings.storage_endpoint.port == 9000


def test_default_locations_follow_data_dir(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YADA_DATA_DIR", "~/my data")

    settings = load()

    assert settings.data_dir == home / "my data"
    assert settings.database_url == f"sqlite:///{home}/my data/yada.db"
    assert str(settings.storage_url) == (home / "my data" / "documents").as_uri()


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"storage_provider": "s3"}, "requires storage_url"),
        ({"storage_url": "s3://yada-documents"}, "requires a file:// storage_url"),
        ({"storage_provider": "s3", "storage_url": "file:///srv/documents"}, "requires an s3:// storage_url"),
        # pydantic would otherwise read "file:relative/x" as the absolute path "/relative/x"
        ({"storage_url": "file:relative/documents"}, "<scheme>://"),
        ({"storage_endpoint": "http://localhost:9000"}, "only to the 's3' storage provider"),
    ],
    ids=["s3-without-url", "local-with-s3-url", "s3-with-file-url", "file-url-without-slashes", "endpoint-with-local"],
)
def test_storage_configuration_must_suit_the_provider(values: dict[str, str], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        load(**values)


def test_database_may_be_postgresql() -> None:
    assert load(database_url="postgresql://yada@localhost/yada").database_url == "postgresql://yada@localhost/yada"


@pytest.mark.parametrize(
    "database_url",
    ["sqlite:///yada.db", "not a url"],
    ids=["relative-sqlite-path", "not-a-url"],
)
def test_invalid_database_url_is_a_settings_error(database_url: str) -> None:
    with pytest.raises(ValidationError, match="database_url"):
        load(database_url=database_url)


@pytest.mark.parametrize(
    "data_dir",
    ["data", "~unknown-user-xyz/data"],
    ids=["relative", "unknown-user"],  # unknown-user: regression, used to escape as RuntimeError
)
def test_invalid_data_dir_is_a_settings_error(data_dir: str) -> None:
    with pytest.raises(ValidationError, match="data_dir"):
        load(data_dir=data_dir)


def test_loading_settings_creates_nothing(home: Path, tmp_path: Path) -> None:
    before = sorted(tmp_path.rglob("*"))

    load()
    load(data_dir=str(tmp_path / "data"), storage_url="file:///nonexistent/yada/documents")

    assert sorted(tmp_path.rglob("*")) == before
    assert not home.exists()
