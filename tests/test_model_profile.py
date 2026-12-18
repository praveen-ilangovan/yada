"""Model profiles: loading by name or path, validation (bounds, unknown fields, secrets), and every shipped profile."""

from pathlib import Path

import pytest

from yada.agent.budget import CallBudget, FixedBudget
from yada.model_profile import ModelProfileError, configured_profile, load_model_profile
from yada.settings import PROJECT_ROOT, LlmProvider, LlmReasoningEffort, Settings

SHIPPED = PROJECT_ROOT / "config" / "models"
VALID = 'provider = "ollama"\nname = "m:7b"\ncontext_window = 8192\nmax_output_tokens = 2048\n'


def write(directory: Path, text: str, name: str = "m") -> Path:
    path = directory / f"{name}.toml"
    path.write_text(text)
    return path


@pytest.mark.parametrize("path", sorted(SHIPPED.glob("*.toml")), ids=lambda p: p.stem)
def test_every_shipped_profile_is_valid(path: Path) -> None:
    profile = load_model_profile(path.stem, SHIPPED)

    assert profile.max_output_tokens < profile.context_window


def test_no_profile_is_selected_by_default_and_the_error_names_the_shipped_ones(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("YADA_LLM_PROFILE", raising=False)
    settings = Settings(_env_file=None)

    assert settings.llm_profile is None
    with pytest.raises(ModelProfileError, match=r"no model profile selected: .*gemma4-31b.*gpt-6.2-sol"):
        configured_profile(settings)


def test_the_benchmark_models_have_profiles() -> None:
    assert configured_profile(Settings(_env_file=None, llm_profile="gpt-oss-20b")).name == "gpt-oss:20b"
    assert {p.stem for p in SHIPPED.glob("*.toml")} >= {
        "gpt-oss-20b", "gemma4-31b", "qwen3.8-27b", "qwen3.6-35b-a3b",
        "gpt-6-luna", "gpt-5.6-luna", "gpt-6.2-sol", "gpt-6.2-astra",
    }  # fmt: skip
    sol = load_model_profile("gpt-6.2-sol", SHIPPED)
    assert (sol.provider, sol.reasoning_effort) == (LlmProvider.OPENAI_RESPONSES, LlmReasoningEffort.HIGH)


@pytest.mark.parametrize("path", sorted(SHIPPED.glob("*.toml")), ids=lambda p: p.stem)
def test_every_shipped_profile_gives_its_intended_budget(path: Path) -> None:
    profile = load_model_profile(path.stem, SHIPPED)
    evaluated = path.stem != "gpt-oss-20b"  # the evaluation's seven: one window and output limit for all

    assert FixedBudget().within(profile.context_window, profile.max_output_tokens) == (
        CallBudget(244_736, 16_384) if evaluated else CallBudget(27_648, 4096)  # run-005's for gpt-oss
    )


def test_a_profile_is_found_by_name_in_the_directory_or_by_path(tmp_path: Path) -> None:
    path = write(tmp_path, VALID)

    assert load_model_profile("m", tmp_path) == load_model_profile(str(path), Path("/nowhere"))
    assert load_model_profile("m", tmp_path).context_window == 8192


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (VALID.replace("context_window", "context_windw"), "context_windw: Extra inputs are not permitted"),
        (VALID + 'api_key = "sk-123"\n', "never holds a secret"),
        (VALID.replace("2048", "8192"), r"max_output_tokens \(8192\) must be less than context_window \(8192\)"),
        (VALID.replace('"m:7b"', '" "'), "name must name a model"),
        (VALID.replace('"ollama"', '"llamafile"'), "provider"),
        (VALID + 'revision = ""\n', "revision must not be empty"),
        (VALID + 'display_name = " "\n', "display_name must not be empty"),
        ("provider = ", "cannot be read"),
    ],
    ids=["unknown-field", "secret", "output-not-within-window", "empty-name", "unknown-provider", "empty-revision",
         "empty-display-name", "not-toml"],
)  # fmt: skip
def test_an_invalid_profile_is_refused_with_what_is_wrong(tmp_path: Path, text: str, message: str) -> None:
    write(tmp_path, text)

    with pytest.raises(ModelProfileError, match=message):
        load_model_profile("m", tmp_path)


def test_a_missing_profile_lists_the_profiles_there_are(tmp_path: Path) -> None:
    write(tmp_path, VALID, "local-a")
    write(tmp_path, VALID, "local-b")

    with pytest.raises(ModelProfileError, match=r"'gone' not found .*profiles in .*: local-a, local-b"):
        load_model_profile("gone", tmp_path)


CURATOR = '[curator]\nname = "m:7b"\ncontext_window = 8192\nmax_output_tokens = 2048\n'
HOSTED = 'provider = "openai_responses"\nname = "gpt-x"\ncontext_window = 8192\nmax_output_tokens = 2048\n'


def test_only_gemma4_declares_a_curator() -> None:
    curators = {path.stem for path in SHIPPED.glob("*.toml") if load_model_profile(path.stem, SHIPPED).curator}

    assert curators == {"gemma4-31b"}


def test_a_curator_table_holds_only_what_it_states(tmp_path: Path) -> None:
    write(tmp_path, VALID.replace("m:7b", "investigator:7b") + 'url = "http://elsewhere:9999"\n' + CURATOR)

    curator = load_model_profile("m", tmp_path).curator

    assert curator is not None
    assert (curator.name, str(curator.url), curator.timeout_seconds) == ("m:7b", "http://localhost:11434/", 3600)
    assert curator.options() == {"num_ctx": 8192, "num_predict": 2048}  # no sampling unless stated


RESPONSES_CURATOR = (
    '[curator]\nprovider = "openai_responses"\nname = "gpt-y"\ncontext_window = 8192\nmax_output_tokens = 2048\n'
    'reasoning_effort = "low"\n'
)


def test_any_profile_may_declare_a_curator_on_the_responses_api(tmp_path: Path) -> None:
    write(tmp_path, HOSTED + RESPONSES_CURATOR)

    curator = load_model_profile("m", tmp_path).curator

    assert curator is not None
    assert (curator.provider.value, curator.name, curator.url, curator.reasoning_effort) == (
        "openai_responses", "gpt-y", None, "low",
    )  # fmt: skip
    assert curator.recorded()["provider"] == "openai_responses"


def test_an_ollama_curator_is_recorded_as_before(tmp_path: Path) -> None:
    write(tmp_path, HOSTED + CURATOR)  # a hosted profile may name an Ollama curator too

    curator = load_model_profile("m", tmp_path).curator

    assert curator is not None
    assert "provider" not in curator.recorded() and "reasoning_effort" not in curator.recorded()
    assert curator.recorded()["url"] == "http://localhost:11434/"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (VALID + CURATOR + 'provider = "openai_compatible"\n', "a curator is run over ollama or openai_responses"),
        (VALID + CURATOR + 'reasoning_effort = "low"\n', "only an openai_responses curator takes it"),
        (HOSTED + RESPONSES_CURATOR + "top_k = 20\n", "an openai_responses curator takes no such sampling"),
        (VALID + CURATOR + 'token = "t"\n', "never holds a secret"),
        (VALID + CURATOR + "top_n = 3\n", "curator.top_n: Extra inputs are not permitted"),
        (VALID + CURATOR.replace("2048", "8192"), r"max_output_tokens \(8192\) must be less than context_window"),
        (VALID + CURATOR.replace('name = "m:7b"\n', ""), "curator.name: Field required"),
        (VALID + CURATOR + "top_p = 1.5\n", "curator.top_p"),
    ],
    ids=[
        "chat-completions",
        "ollama-reasoning",
        "responses-top-k",
        "secret",
        "unknown-field",
        "output-not-within-window",
        "no-name",
        "top-p-out-of-range",
    ],
)
def test_an_invalid_curator_table_is_refused_with_what_is_wrong(tmp_path: Path, text: str, message: str) -> None:
    write(tmp_path, text)

    with pytest.raises(ModelProfileError, match=message):
        load_model_profile("m", tmp_path)
