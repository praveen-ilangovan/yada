"""Storage configuration: data directory, provider, storage URL and endpoint."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from yada.settings import Settings, StorageProvider

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """A temporary home directory, with no YADA_ variables in the environment."""
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    home = (tmp_path / "home").resolve()
    monkeypatch.setenv("HOME", str(home))
    return home


def load(**values: object) -> Settings:
    """Settings from keyword values and the environment, without any .env file."""
    return Settings(_env_file=None, **values)  # type: ignore[call-arg]


# Defaults


def test_defaults(home: Path) -> None:
    settings = load()

    assert settings.data_dir == home / ".local/share/yada"
    assert settings.storage_provider is StorageProvider.LOCAL
    assert str(settings.storage_url) == (home / ".local/share/yada/documents").as_uri()
    assert settings.storage_endpoint is None


def test_provider_values() -> None:
    assert {p.name: p.value for p in StorageProvider} == {"LOCAL": "local", "S3": "s3"}


def test_settings_never_create_directories(home: Path) -> None:
    load()
    load(data_dir=home / "elsewhere")

    assert not home.exists()


# Data directory


def test_data_dir_expands_home(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YADA_DATA_DIR", "~/yada-data")

    assert load().data_dir == home / "yada-data"


def test_data_dir_is_resolved(home: Path) -> None:
    settings = load(data_dir="~/a/../b/./c")

    assert settings.data_dir == home / "b/c"
    assert settings.data_dir.is_absolute()


def test_absolute_data_dir_is_kept(tmp_path: Path, home: Path) -> None:
    assert load(data_dir=str(tmp_path / "data")).data_dir == (tmp_path / "data").resolve()


@pytest.mark.parametrize("value", ["data", "./data", "../data", "~user-that-does-not-exist-xyz/data"])
def test_relative_or_unresolvable_data_dir_is_rejected(home: Path, value: str) -> None:
    with pytest.raises(ValidationError, match="data_dir"):
        load(data_dir=value)


# Local storage URL


def test_default_local_url_follows_data_dir(home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YADA_DATA_DIR", str(tmp_path / "my data"))

    settings = load()

    assert str(settings.storage_url) == (tmp_path / "my data" / "documents").resolve().as_uri()
    assert settings.storage_url is not None and settings.storage_url.path is not None
    assert settings.storage_url.path.endswith("/my%20data/documents")


def test_explicit_local_url(home: Path) -> None:
    settings = load(storage_url="file:///home/user/yada/documents")

    assert str(settings.storage_url) == "file:///home/user/yada/documents"
    assert settings.data_dir == home / ".local/share/yada"


def test_explicit_local_url_is_independent_of_data_dir(home: Path, tmp_path: Path) -> None:
    settings = load(data_dir=str(tmp_path / "data"), storage_url="file:///srv/documents")

    assert str(settings.storage_url) == "file:///srv/documents"


@pytest.mark.parametrize("url", ["file:relative/documents", "file:documents", "/home/user/documents", "documents"])
def test_local_url_without_scheme_separator_is_rejected(home: Path, url: str) -> None:
    with pytest.raises(ValidationError, match="storage_url"):
        load(storage_url=url)


def test_local_url_on_a_remote_host_is_rejected(home: Path) -> None:
    with pytest.raises(ValidationError, match="local path"):
        load(storage_url="file://server/share/documents")


# S3 storage


@pytest.mark.parametrize("url", ["s3://yada-documents", "s3://yada-documents/originals/"])
def test_s3_url(home: Path, url: str) -> None:
    settings = load(storage_provider="s3", storage_url=url)

    assert settings.storage_provider is StorageProvider.S3
    assert str(settings.storage_url) == url
    assert settings.storage_endpoint is None


def test_s3_compatible_endpoint(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YADA_STORAGE_PROVIDER", "s3")
    monkeypatch.setenv("YADA_STORAGE_URL", "s3://yada-documents")
    monkeypatch.setenv("YADA_STORAGE_ENDPOINT", "http://localhost:9000")

    settings = load()

    assert settings.storage_endpoint is not None
    assert (settings.storage_endpoint.scheme, settings.storage_endpoint.host, settings.storage_endpoint.port) == (
        "http",
        "localhost",
        9000,
    )


def test_hosted_s3_compatible_endpoint(home: Path) -> None:
    settings = load(storage_provider="s3", storage_url="s3://docs", storage_endpoint="https://minio.example.com")

    assert settings.storage_endpoint is not None and settings.storage_endpoint.host == "minio.example.com"


def test_missing_s3_url_is_rejected(home: Path) -> None:
    with pytest.raises(ValidationError, match="requires storage_url"):
        load(storage_provider="s3")


def test_s3_url_without_bucket_is_rejected(home: Path) -> None:
    with pytest.raises(ValidationError, match="bucket"):
        load(storage_provider="s3", storage_url="s3://")


@pytest.mark.parametrize("endpoint", ["localhost:9000", "ftp://localhost:9000", "minio"])
def test_endpoint_must_be_http_or_https(home: Path, endpoint: str) -> None:
    with pytest.raises(ValidationError, match="storage_endpoint"):
        load(storage_provider="s3", storage_url="s3://docs", storage_endpoint=endpoint)


def test_endpoint_with_local_provider_is_rejected(home: Path) -> None:
    with pytest.raises(ValidationError, match="only to the 's3' storage provider"):
        load(storage_endpoint="http://localhost:9000")


# Provider validation


@pytest.mark.parametrize("provider", ["minio", "aws", "gcs", "LOCAL", "S3", ""])
def test_invalid_provider_is_rejected(home: Path, provider: str) -> None:
    with pytest.raises(ValidationError, match="storage_provider"):
        load(storage_provider=provider)


@pytest.mark.parametrize(
    ("provider", "url", "message"),
    [
        ("local", "s3://yada-documents", "requires a file:// storage_url"),
        ("local", "http://localhost/documents", "requires a file:// storage_url"),
        ("s3", "file:///home/user/documents", "requires an s3:// storage_url"),
        ("s3", "https://yada-documents.s3.amazonaws.com", "requires an s3:// storage_url"),
    ],
)
def test_provider_and_url_scheme_must_match(home: Path, provider: str, url: str, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        load(storage_provider=provider, storage_url=url)


# Sources and precedence


def test_env_file_values(home: Path, tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "YADA_STORAGE_PROVIDER=s3\nYADA_STORAGE_URL=s3://from-dotenv\nYADA_STORAGE_ENDPOINT=http://localhost:9000\n",
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)  # type: ignore[call-arg]

    assert (settings.storage_provider, str(settings.storage_url)) == (StorageProvider.S3, "s3://from-dotenv")


def test_environment_overrides_env_file(home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"YADA_DATA_DIR={tmp_path / 'dotenv-data'}\nYADA_STORAGE_PROVIDER=s3\nYADA_STORAGE_URL=s3://from-dotenv\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("YADA_DATA_DIR", str(tmp_path / "env-data"))
    monkeypatch.setenv("YADA_STORAGE_PROVIDER", "local")
    monkeypatch.setenv("YADA_STORAGE_URL", "file:///srv/from-environment")

    settings = Settings(_env_file=env_file)  # type: ignore[call-arg]

    assert settings.data_dir == (tmp_path / "env-data").resolve()
    assert settings.storage_provider is StorageProvider.LOCAL
    assert str(settings.storage_url) == "file:///srv/from-environment"


def test_default_url_uses_data_dir_from_env_file(home: Path, tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(f"YADA_DATA_DIR={tmp_path / 'dotenv-data'}\n", encoding="utf-8")

    settings = Settings(_env_file=env_file)  # type: ignore[call-arg]

    assert str(settings.storage_url) == (tmp_path / "dotenv-data" / "documents").resolve().as_uri()


def test_settings_are_immutable(home: Path) -> None:
    settings = load()

    with pytest.raises(ValidationError):
        settings.storage_provider = StorageProvider.S3  # type: ignore[misc]


# Working directory independence


def test_same_settings_from_any_working_directory(home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    monkeypatch.setenv("YADA_DATA_DIR", "~/data")

    monkeypatch.chdir(first)
    from_first = load()
    monkeypatch.chdir(second)
    from_second = load()

    assert from_first == from_second
    assert from_first.data_dir == home / "data"


def test_subprocess_in_another_directory_resolves_the_same_paths(home: Path, tmp_path: Path) -> None:
    code = "from yada.settings import Settings; s = Settings(_env_file=None); print(s.data_dir); print(s.storage_url)"
    environment = {**os.environ, "HOME": str(home), "YADA_DATA_DIR": "~/data"}

    result = subprocess.run(
        [sys.executable, "-c", code], cwd=tmp_path, env=environment, capture_output=True, text=True, check=True
    )

    assert result.stdout.splitlines() == [str(home / "data"), (home / "data" / "documents").as_uri()]
