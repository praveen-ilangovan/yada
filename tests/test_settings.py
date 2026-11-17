"""The configuration mechanism: .env loading, environment precedence and the YADA_ prefix.

The tests use throwaway subclasses with a temporary field and a temporary .env,
so they depend on no real application setting or .env file. Storage settings are
tested in test_storage_settings.py.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError
from pydantic_settings import SettingsConfigDict

from yada.settings import ENV_FILE, PROJECT_ROOT, Settings

REPO_ROOT = Path(__file__).resolve().parents[1]


def settings_class(env_file: Path) -> type[Settings]:
    """A Settings subclass with one temporary field, reading the given .env file."""

    class ProbeSettings(Settings):
        model_config = SettingsConfigDict(env_file=env_file)

        probe: str = "default"

    return ProbeSettings


@pytest.fixture(autouse=True)
def no_yada_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Isolate every test from the caller's YADA_ variables and home directory."""
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


def test_settings_can_be_instantiated() -> None:
    assert isinstance(Settings(), Settings)


def test_env_file_is_the_project_root_env() -> None:
    assert PROJECT_ROOT == REPO_ROOT
    assert ENV_FILE == REPO_ROOT / ".env"
    assert ENV_FILE.is_absolute()
    assert Settings.model_config["env_file"] == ENV_FILE


def test_prefix_is_yada() -> None:
    assert Settings.model_config["env_prefix"] == "YADA_"


def test_default_applies_without_env_file_or_variable(tmp_path: Path) -> None:
    assert settings_class(tmp_path / "missing.env")().probe == "default"


def test_env_file_is_loaded(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("YADA_PROBE=from-dotenv\n", encoding="utf-8")

    assert settings_class(env_file)().probe == "from-dotenv"


def test_environment_variable_overrides_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("YADA_PROBE=from-dotenv\n", encoding="utf-8")
    monkeypatch.setenv("YADA_PROBE", "from-environment")

    assert settings_class(env_file)().probe == "from-environment"


def test_environment_variable_applies_without_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YADA_PROBE", "from-environment")

    assert settings_class(tmp_path / "missing.env")().probe == "from-environment"


def test_unprefixed_names_are_not_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("PROBE=unprefixed\nOTHER_TOOL_SETTING=x\n", encoding="utf-8")
    monkeypatch.setenv("PROBE", "unprefixed")

    assert settings_class(env_file)().probe == "default"


def test_names_that_are_not_settings_are_ignored(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("YADA_PROBE=ok\nYADA_UNKNOWN=x\nOTHER_TOOL_SETTING=x\n", encoding="utf-8")

    loaded = settings_class(env_file)()

    assert loaded.probe == "ok"
    assert not {"unknown", "other_tool_setting"} & set(loaded.model_dump())


def test_settings_are_immutable(tmp_path: Path) -> None:
    loaded = settings_class(tmp_path / "missing.env")()

    with pytest.raises(ValidationError):
        loaded.probe = "changed"  # type: ignore[misc]


def test_working_directory_does_not_change_the_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    other = tmp_path / "elsewhere"
    other.mkdir()
    (other / ".env").write_text("YADA_PROBE=from-working-directory\n", encoding="utf-8")
    project_env = tmp_path / "project.env"
    project_env.write_text("YADA_PROBE=from-project\n", encoding="utf-8")
    monkeypatch.chdir(other)

    assert settings_class(project_env)().probe == "from-project"


def test_env_file_resolves_to_the_project_root_from_another_directory(tmp_path: Path) -> None:
    code = "from yada.settings import Settings; print(Settings.model_config['env_file'])"

    result = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, check=True)

    assert result.stdout.strip() == str(REPO_ROOT / ".env")


def test_env_file_is_ignored_by_git() -> None:
    result = subprocess.run(
        ["git", "check-ignore", "-q", ".env"], cwd=REPO_ROOT, capture_output=True, check=False
    )

    assert result.returncode == 0


def test_settings_fields_are_exactly_the_storage_configuration() -> None:
    assert list(Settings.model_fields) == ["data_dir", "storage_provider", "storage_url", "storage_endpoint"]
