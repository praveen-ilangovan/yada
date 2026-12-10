"""The models a person chooses from, and the ones they last chose (product decision of 2026-12-05): the backend's
profiles in alphabetical order of display name, a lightweight availability check made when the catalogue is read, and
the selection remembered in the database."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from yada.api.app import create_app
from yada.model_catalogue import Availability, ModelCatalogue
from yada.run_configuration import SelectionError
from yada.settings import PROJECT_ROOT, Settings

OLLAMA = "http://localhost:11434"
REMOTE = "http://gpu-box:11434"
CURATES = '\n[curator]\nname = "{name}"\ncontext_window = 32768\nmax_output_tokens = 4096\n'


def write(directory: Path, name: str, text: str) -> None:
    (directory / f"{name}.toml").write_text(text)


def ollama(model: str, display: str | None = None, extra: str = "", curates: bool = False) -> str:
    text = f'provider = "ollama"\nname = "{model}"\ncontext_window = 32768\nmax_output_tokens = 4096\n'
    text += f'display_name = "{display}"\n' if display else ""
    return text + extra + (CURATES.format(name=model) if curates else "")


HOSTED = 'provider = "openai_responses"\nname = "gpt-x"\ncontext_window = 32768\nmax_output_tokens = 4096\n'


class Servers:
    """Ollama servers' model lists (a URL to names and digests, or why it could not be asked); counts requests."""

    def __init__(self, listed: dict[str, dict[str, str] | str]) -> None:
        self.listed = listed
        self.asked: list[str] = []

    def __call__(self, url: str) -> dict[str, str] | str:
        self.asked.append(url)
        return self.listed.get(url, f"Ollama is not reachable at {url}")


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    path = tmp_path / "models"
    path.mkdir()
    return path


def catalogue(engine: Engine, directory: Path, servers: Servers, key: str | None = None) -> ModelCatalogue:
    settings = Settings(_env_file=None, llm_profiles_dir=directory, llm_api_key=key)
    return ModelCatalogue(settings, engine, servers)


def test_models_are_listed_by_display_name_with_the_profile_name_when_there_is_none(
    engine: Engine, directory: Path
) -> None:
    write(directory, "zeta", ollama("z:1b", "Alpha model"))
    write(directory, "beta", ollama("b:1b"))
    write(directory, "alpha", ollama("a:1b", "gamma model"))
    write(directory, "broken", "provider = ")  # cannot be read: cannot be chosen

    listed = catalogue(engine, directory, Servers({})).models()

    assert [(m.id, m.display_name) for m in listed] == [
        ("zeta", "Alpha model"),
        ("beta", "beta"),
        ("alpha", "gamma model"),
    ]


def test_every_shipped_profile_can_investigate_and_only_gemma4_can_curate(engine: Engine) -> None:
    listed = catalogue(engine, PROJECT_ROOT / "config" / "models", Servers({})).models()

    assert len(listed) == 8
    assert [m.id for m in listed if m.curator is not None] == ["gemma4-31b"]


def test_availability_is_what_ollama_lists_or_whether_a_key_is_configured(engine: Engine, directory: Path) -> None:
    write(directory, "here", ollama("here:8b", curates=True))
    write(directory, "latest", ollama("plain"))
    write(directory, "missing", ollama("missing:8b"))
    write(directory, "pinned", ollama("here:8b", extra='revision = "aaaaaaaaaaaa"\n'))
    write(directory, "remote", ollama("far:8b", extra=f'url = "{REMOTE}"\n'))
    write(directory, "hosted", HOSTED)
    servers = Servers({OLLAMA: {"here:8b": "bbbbbbbbbbbbbbbb", "plain:latest": "cccc"}})

    without_key = {m.id: m for m in catalogue(engine, directory, servers).models()}
    with_key = {m.id: m for m in catalogue(engine, directory, servers, key="sk-test").models()}

    assert without_key["here"].investigator == Availability("here:8b", True)
    assert without_key["here"].curator == Availability("here:8b", True)
    assert without_key["latest"].investigator.available  # an untagged name is its :latest
    assert (
        without_key["missing"].investigator.reason
        == f"Ollama at {OLLAMA} does not have missing:8b (ollama pull missing:8b)"
    )
    assert without_key["pinned"].investigator.reason == f"Ollama at {OLLAMA} has another revision of here:8b"
    assert without_key["remote"].investigator.reason == f"Ollama is not reachable at {REMOTE}"
    assert without_key["hosted"].investigator == Availability(
        "gpt-x", False, "no API key is configured (YADA_LLM_API_KEY)"
    )
    assert with_key["hosted"].investigator == Availability("gpt-x", True)  # a key, and no call is made
    assert servers.asked == [OLLAMA, REMOTE, OLLAMA, REMOTE]  # once per server each time the catalogue is read


# --- preferences ---------------------------------------------------------------------------------


@pytest.fixture
def choices(engine: Engine, directory: Path) -> ModelCatalogue:
    write(directory, "b-model", ollama("b:8b", curates=True))
    write(directory, "a-model", ollama("a:8b"))
    write(directory, "c-model", ollama("c:8b", curates=True))
    return catalogue(engine, directory, Servers({}))


def test_on_first_launch_the_first_of_each_list_is_selected(choices: ModelCatalogue) -> None:
    preferences = choices.preferences()

    assert (preferences.investigator, preferences.curator) == ("a-model", "b-model")


def test_a_choice_is_remembered_at_once_and_after_a_restart_the_other_kept(
    choices: ModelCatalogue, engine: Engine, directory: Path
) -> None:
    choices.choose(investigator="c-model")
    choices.choose(curator="c-model")

    restarted = catalogue(engine, directory, Servers({})).preferences()

    assert (restarted.investigator, restarted.curator) == ("c-model", "c-model")


@pytest.mark.parametrize(
    ("choice", "message"),
    [
        ({"investigator": "no-such-model"}, "'no-such-model' is not in the catalogue"),
        ({"curator": "a-model"}, "'a-model' cannot curate"),
    ],
    ids=["unknown", "does-not-curate"],
)
def test_a_choice_that_is_not_a_model_to_choose_is_refused(
    choices: ModelCatalogue, choice: dict[str, str], message: str
) -> None:
    with pytest.raises(SelectionError, match=message):
        choices.choose(**choice)

    assert choices.preferences().investigator == "a-model"  # nothing remembered


def test_a_remembered_model_that_has_gone_gives_way_to_the_first_of_its_list(
    choices: ModelCatalogue, directory: Path
) -> None:
    choices.choose("c-model", "c-model")
    (directory / "c-model.toml").unlink()

    preferences = choices.preferences()

    assert (preferences.investigator, preferences.curator) == ("a-model", "b-model")


def test_with_no_profiles_nothing_is_selected(engine: Engine, directory: Path) -> None:
    preferences = catalogue(engine, directory, Servers({})).preferences()

    assert (preferences.investigator, preferences.curator) == (None, None)


# --- the API -----------------------------------------------------------------------------------


@pytest.fixture
def client(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("YADA_DATA_DIR", str(tmp_path / "data"))
    with TestClient(create_app()) as client:
        services: Any = client.app.state.services  # type: ignore[attr-defined]
        services.models._servers = Servers({OLLAMA: {"gemma4:31b": "17ba34c06c80"}})
        yield client


def test_the_api_lists_the_models_and_their_availability(client: TestClient) -> None:
    listed = client.get("/api/v1/models").json()

    gemma = next(m for m in listed if m["id"] == "gemma4-31b")
    assert gemma == {
        "id": "gemma4-31b",
        "display_name": "gemma4-31b",
        "provider": "ollama",
        "provider_name": "Ollama",  # as the shipped profile names it, apart from the protocol
        "investigator": {"model": "gemma4:31b", "available": True, "reason": None},
        "curator": {"model": "gemma4:31b", "available": True, "reason": None},
    }
    assert [m["display_name"] for m in listed] == sorted((m["display_name"] for m in listed), key=str.casefold)


def test_the_api_remembers_a_choice_and_refuses_one_that_is_not_a_model(client: TestClient) -> None:
    first = client.get("/api/v1/preferences/models").json()
    chosen = client.put("/api/v1/preferences/models", json={"investigator": "qwen3.8-27b"})
    refused = client.put("/api/v1/preferences/models", json={"curator": "qwen3.8-27b"})

    assert first == {"investigator": "gemma4-31b", "curator": "gemma4-31b"}
    assert chosen.status_code == 200 and chosen.json() == {"investigator": "qwen3.8-27b", "curator": "gemma4-31b"}
    assert refused.status_code == 422 and "cannot curate" in refused.json()["detail"]
    assert client.get("/api/v1/preferences/models").json() == chosen.json()


def test_a_model_names_who_provides_it_only_when_its_profile_does(engine: Engine, directory: Path) -> None:
    write(directory, "named", 'provider_name = "Home lab"\n' + ollama("n:1b"))
    write(directory, "plain", ollama("p:1b"))

    listed = {m.id: (m.provider, m.provider_name) for m in catalogue(engine, directory, Servers({})).models()}

    assert listed == {"named": ("ollama", "Home lab"), "plain": ("ollama", None)}  # the protocol is always apart
