"""YADA's configuration: defaults, sources, derived storage location and our validation rules."""

import os
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from yada.settings import EmbeddingProvider, Settings, StorageProvider, VectorSearchProvider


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
    assert settings.models_dir == home / ".local/share/yada/models"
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
    assert settings.models_dir == home / ".local/share/yada/models"  # models do not follow data_dir


def test_models_dir_is_set_on_its_own(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YADA_MODELS_DIR", "~/models")

    assert load().models_dir == home / "models"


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


@pytest.mark.parametrize("setting", ["data_dir", "models_dir"])
@pytest.mark.parametrize(
    "value",
    ["data", "~unknown-user-xyz/data"],
    ids=["relative", "unknown-user"],  # unknown-user: regression, used to escape as RuntimeError
)
def test_invalid_directory_is_a_settings_error(setting: str, value: str) -> None:
    with pytest.raises(ValidationError, match=setting):
        load(**{setting: value})


def test_loading_settings_creates_nothing(home: Path, tmp_path: Path) -> None:
    before = sorted(tmp_path.rglob("*"))

    load()
    load(data_dir=str(tmp_path / "data"), storage_url="file:///nonexistent/yada/documents")

    assert sorted(tmp_path.rglob("*")) == before
    assert not home.exists()


def test_embedding_defaults_are_the_local_qwen3_model_through_ollama() -> None:
    settings = load()

    assert settings.embedding_provider is EmbeddingProvider.OLLAMA
    assert settings.embedding_model == "qwen3-embedding:0.6b"
    assert settings.embedding_model_revision is None
    assert settings.embedding_url is None  # the provider's local default
    assert settings.embedding_dimensions is None
    assert (settings.unit_token_budget, settings.embedding_max_input_tokens) == (512, 2048)
    assert settings.embedding_document_instruction == ""
    assert settings.embedding_query_instruction.startswith(
        "Instruct: "
    ) and settings.embedding_query_instruction.endswith("\nQuery:")
    assert settings.vector_search_provider is VectorSearchProvider.EXACT


def test_embedding_settings_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YADA_EMBEDDING_MODEL", "bge-m3")
    monkeypatch.setenv("YADA_EMBEDDING_URL", "http://gpu-box:11434")
    monkeypatch.setenv("YADA_EMBEDDING_DIMENSIONS", "256")

    settings = load()

    assert (settings.embedding_model, str(settings.embedding_url), settings.embedding_dimensions) == (
        "bge-m3",
        "http://gpu-box:11434/",
        256,
    )


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"unit_token_budget": 2048}, "must exceed unit_token_budget"),
        ({"embedding_model": " "}, "must name a model"),
        ({"embedding_model_revision": ""}, "must not be empty"),
        ({"embedding_dimensions": 0}, "greater than 0"),
        ({"embedding_provider": "openai"}, "embedding_provider"),
    ],
    ids=["budget-over-input", "blank-model", "blank-revision", "zero-dimensions", "unknown-provider"],
)
def test_embedding_configuration_is_validated(values: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        load(**values)


def test_agent_budgets_are_configurable_and_checked() -> None:
    from yada.agent import tool_limits

    roomy = Settings(agent_max_steps=200, agent_search_results_max=50, agent_read_chars_max=40_000)

    assert roomy.agent_max_steps == 200 and tool_limits(roomy).search_results_max == 50
    assert tool_limits(roomy).read_chars_max == 40_000
    assert tool_limits(roomy, prompt_tokens=8192).read_chars_max == 16_384  # about half a call's prompt budget
    assert (tool_limits(Settings()).search_results, tool_limits(Settings()).read_chars) == (5, 6000)  # as before
    with pytest.raises(ValidationError, match=r"agent_search_results .* must not exceed agent_search_results_max"):
        Settings(agent_search_results=30)
    with pytest.raises(ValidationError, match=r"agent_read_chars .* must not exceed agent_read_chars_max"):
        Settings(agent_read_chars=30_000)
    assert tool_limits(Settings(agent_search_results_max=500)).search_results_max == 500  # no ceiling
    with pytest.raises(ValidationError):
        Settings(agent_search_results=0)


def test_list_documents_limits_are_configurable_and_checked() -> None:
    from yada.agent import tool_limits

    assert (tool_limits(Settings()).documents_listed, tool_limits(Settings()).documents_listed_max) == (20, 100)
    narrow = tool_limits(Settings(agent_documents_listed=5, agent_documents_listed_max=10))
    assert (narrow.documents_listed, narrow.documents_listed_max) == (5, 10)
    with pytest.raises(ValidationError, match=r"agent_documents_listed .* must not exceed agent_documents_listed_max"):
        Settings(agent_documents_listed=30, agent_documents_listed_max=20)


def test_read_document_before_maximum_is_configurable() -> None:
    from yada.agent import tool_limits

    assert tool_limits(Settings()).read_before_max == 20
    assert tool_limits(Settings(agent_read_before_max=3)).read_before_max == 3
    with pytest.raises(ValidationError):
        Settings(agent_read_before_max=0)


def test_list_sections_limits_are_configurable_and_checked() -> None:
    from yada.agent import tool_limits

    assert (tool_limits(Settings()).sections_listed, tool_limits(Settings()).sections_listed_max) == (120, 240)
    narrow = tool_limits(Settings(agent_sections_listed=5, agent_sections_listed_max=10))
    assert (narrow.sections_listed, narrow.sections_listed_max) == (5, 10)
    with pytest.raises(ValidationError, match=r"agent_sections_listed .* must not exceed agent_sections_listed_max"):
        Settings(agent_sections_listed=300)


def test_list_blocks_limits_are_configurable_and_checked() -> None:
    from yada.agent import tool_limits

    assert (tool_limits(Settings()).blocks_listed, tool_limits(Settings()).blocks_listed_max) == (120, 240)
    with pytest.raises(ValidationError, match=r"agent_blocks_listed .* must not exceed agent_blocks_listed_max"):
        Settings(agent_blocks_listed=241)


def test_the_event_tools_limits_reach_the_agent_from_settings() -> None:
    from yada.agent import event_limits, tool_limits

    settings = Settings(agent_events_listed=7, agent_events_found=9, agent_preview_chars=50, agent_read_chars=900)
    limits = event_limits(settings, tool_limits(settings))

    assert (limits.events_listed, limits.events_listed_max, limits.events_found, limits.events_found_max) == (
        7,
        100,
        9,
        100,
    )
    assert (limits.read_chars, limits.read_chars_max, limits.preview_chars) == (900, 24_000, 50)


def test_event_tool_limits_are_configurable_and_checked() -> None:
    settings = Settings(agent_events_listed=7, agent_events_found=9)
    assert (settings.agent_events_listed, settings.agent_events_listed_max) == (7, 100)
    assert (settings.agent_events_found, settings.agent_events_found_max) == (9, 100)
    with pytest.raises(ValidationError, match=r"agent_events_listed \(101\) must not exceed agent_events_listed_max"):
        Settings(agent_events_listed=101)
    with pytest.raises(ValidationError, match=r"agent_events_found \(101\) must not exceed agent_events_found_max"):
        Settings(agent_events_found=101)


def test_note_limits_are_configurable_and_checked() -> None:
    from yada.agent import tool_limits

    limits = tool_limits(Settings(agent_notes_listed=3, agent_note_chars_max=500, agent_note_title_chars_max=40))
    assert (limits.notes_listed, limits.notes_listed_max, limits.note_chars_max, limits.note_title_chars_max) == (
        3,
        100,
        500,
        40,
    )
    defaults = tool_limits(Settings())
    assert (defaults.notes_listed, defaults.note_chars_max, defaults.note_title_chars_max) == (20, 4000, 120)
    with pytest.raises(ValidationError, match=r"agent_notes_listed .* must not exceed agent_notes_listed_max"):
        Settings(agent_notes_listed=101)


def test_read_coverage_limits_are_configurable_and_checked() -> None:
    from yada.agent import tool_limits

    limits = tool_limits(Settings(agent_coverage_listed=5, agent_coverage_listed_max=9))
    assert (limits.coverage_listed, limits.coverage_listed_max) == (5, 9)
    assert (tool_limits(Settings()).coverage_listed, tool_limits(Settings()).coverage_listed_max) == (120, 240)
    with pytest.raises(ValidationError, match=r"agent_coverage_listed .* must not exceed agent_coverage_listed_max"):
        Settings(agent_coverage_listed=241)


def test_list_feus_limits_are_configurable_and_checked() -> None:
    from yada.agent import tool_limits

    assert (tool_limits(Settings()).feus_listed, tool_limits(Settings()).feus_listed_max) == (5, 20)
    with pytest.raises(ValidationError, match=r"agent_feus_listed .* must not exceed agent_feus_listed_max"):
        Settings(agent_feus_listed=21)


def test_search_sections_limits_are_configurable_and_checked() -> None:
    from yada.agent import tool_limits

    assert (tool_limits(Settings()).sections_found, tool_limits(Settings()).sections_found_max) == (20, 100)
    with pytest.raises(ValidationError, match=r"agent_sections_found .* must not exceed agent_sections_found_max"):
        Settings(agent_sections_found=101)


def test_navigation_and_preview_limits_are_configurable_and_checked() -> None:
    from yada.agent import tool_limits

    limits = tool_limits(Settings())
    assert (limits.children_listed, limits.children_listed_max, limits.preview_chars) == (120, 240, 120)
    assert tool_limits(Settings(agent_preview_chars=40)).preview_chars == 40
    with pytest.raises(ValidationError, match=r"agent_children_listed .* must not exceed agent_children_listed_max"):
        Settings(agent_children_listed=300)
