"""Model profiles: one language model's configuration, kept in a TOML file of its own.

A profile says which model YADA talks to and how (provider, name, revision, URL, sampling, reasoning, provider
options), and the **safe operating bounds** the model is run within: ``context_window``, the most tokens one call may
hold (prompt and response together; for Ollama, the window the model is loaded with), and ``max_output_tokens``, the
most one response may have. They are operating limits, chosen per model and possibly below what the model can take;
the agent's harness budgets every call within them (``yada.agent.budget``), with no further setting.

Profiles live in ``config/models/<name>.toml`` (``llm_profiles_dir``); ``llm_profile`` selects one by name or path. A
profile is independent of how it is used and never holds a secret: an API key is a setting (``llm_api_key``, from
the environment), and a profile naming one is refused.

A profile may also declare, in a ``curator`` table of its own, how its model is run as the context curator
(``CuratorProfile``): only for an Ollama model, with every value stated there. Nothing is taken from the profile's
other fields, and nothing is merged (product decision of 2026-12-05).
"""

import tomllib
from pathlib import Path
from typing import Any, Self

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    PositiveFloat,
    PositiveInt,
    ValidationError,
    model_validator,
)

from yada.exceptions import YadaException
from yada.settings import LlmOutputLimitParameter, LlmProvider, LlmReasoningEffort, Settings

SECRET_KEYS = frozenset({"api_key", "key", "token", "secret", "password"})


class ModelProfileError(YadaException):
    """A profile cannot be found, read or used."""


def _refuse_secrets(data: Any) -> Any:
    if isinstance(data, dict):
        secret = sorted(k for k in data if str(k).lower() in SECRET_KEYS)
        if secret:
            raise ValueError(
                f"a profile never holds a secret ({', '.join(secret)}): set the API key in the environment "
                "(YADA_LLM_API_KEY) or .env"
            )
    return data


DEFAULT_OLLAMA_URL = "http://localhost:11434"
"""Ollama's own address: where a curator is served when its table names no ``url``."""


CURATOR_PROVIDER = "ollama"
"""The protocol every curator is run over (``CuratorProfile``: an Ollama model; ``OllamaCurator``)."""


class CuratorProfile(BaseModel):
    """How a profile's model is run as the context curator (``yada.agent.curation.OllamaCurator``): an Ollama model,
    every value stated in the profile's ``curator`` table, none taken from the profile's other fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    """The model as Ollama names it."""

    url: AnyHttpUrl = AnyHttpUrl(DEFAULT_OLLAMA_URL)
    """The Ollama server the curator is served by; Ollama's own address when omitted (never the profile's ``url``)."""

    context_window: PositiveInt
    """The context window the curator is loaded with (Ollama's ``num_ctx``)."""

    max_output_tokens: PositiveInt
    """The most tokens one curator call may generate, its thinking included (Ollama's ``num_predict``)."""

    temperature: float | None = Field(default=None, ge=0)
    """Sampling temperature; sent only when set."""

    top_p: float | None = Field(default=None, gt=0, le=1)
    """Nucleus sampling; sent only when set."""

    top_k: PositiveInt | None = None
    """Top-k sampling; sent only when set."""

    seed: int | None = None
    """A sampling seed; sent only when set."""

    timeout_seconds: PositiveFloat = 3600.0
    """How long one curator call may take."""

    @model_validator(mode="before")
    @classmethod
    def _no_secrets(cls, data: Any) -> Any:
        return _refuse_secrets(data)

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not self.name.strip():
            raise ValueError("name must name a model")
        if self.max_output_tokens >= self.context_window:
            raise ValueError(
                f"max_output_tokens ({self.max_output_tokens}) must be less than context_window "
                f"({self.context_window}): a call holds the prompt too"
            )
        return self

    def options(self) -> dict[str, Any]:
        """The Ollama options a curator call is made with: the window and output limit, and each sampling value set."""
        sampling = {"temperature": self.temperature, "top_p": self.top_p, "top_k": self.top_k, "seed": self.seed}
        return {
            "num_ctx": self.context_window,
            "num_predict": self.max_output_tokens,
            **{name: value for name, value in sampling.items() if value is not None},
        }


class ModelProfile(BaseModel):
    """One model's configuration and safe operating bounds."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    provider: LlmProvider
    """How YADA talks to the model: the integration protocol (Ollama's API, an OpenAI-compatible API, OpenAI's
    Responses API), not who provides it."""

    provider_name: str | None = None
    """Who provides the model, as the application shows it (e.g. ``OpenRouter``), purely presentation and independent of
    ``provider``; when omitted, the application names the protocol instead."""

    display_name: str | None = None
    """How the application shows the model, purely presentation; the profile's name (its file's) when omitted."""

    name: str
    """The model as the provider names it (e.g. ``gpt-oss:20b``, ``gpt-6.2-sol``). YADA never downloads it: it must
    already be available to the provider (for Ollama: ``ollama pull <name>``)."""

    revision: str | None = None
    """Pins the model's exact revision as the provider identifies it (for Ollama, its digest or a prefix of at least
    12 hex digits; for a hosted model, the snapshot that must answer). When omitted, whichever is available is used."""

    url: AnyHttpUrl | None = None
    """Where the provider's server is; each provider has a default. For ``openai_compatible`` and
    ``openai_responses``, the API's base URL with its version (e.g. ``https://openrouter.ai/api/v1``)."""

    context_window: PositiveInt
    """The most tokens one call may hold, prompt and response together: the model's safe bound (for Ollama, the
    window it is loaded with, so also its memory)."""

    max_output_tokens: PositiveInt
    """The most tokens one response may have (reasoning included, for models that reason): the model's safe bound."""

    temperature: float | None = Field(default=None, ge=0)
    """Sampling temperature; the model's own default when omitted."""

    seed: int | None = None
    """A sampling seed, for repeatable responses where the provider supports it (not ``openai_responses``)."""

    reasoning_effort: LlmReasoningEffort | None = None
    """For ``openai_compatible`` and ``openai_responses``: how much a reasoning model reasons; the model's own default
    when omitted. Sent only when set, and recorded with every response's model."""

    output_limit_parameter: LlmOutputLimitParameter | None = None
    """For ``openai_compatible``: the request field the output limit goes in; when omitted, ``max_completion_tokens``
    for OpenAI's own API and ``max_tokens`` for any other."""

    reasoning_field: str | None = None
    """For ``openai_compatible``: the assistant-message field a model's reasoning is sent back in (``reasoning`` for
    OpenRouter, ``reasoning_content`` for vLLM or DeepSeek). When omitted it is not sent back; it is still recorded."""

    timeout_seconds: PositiveFloat = 600.0
    """How long to wait for one response: a local model can be slow, the first time especially (loading)."""

    max_retries: int = Field(default=2, ge=0)
    """For ``openai_compatible`` and ``openai_responses``: how many times a rate-limited or transiently failed request
    is retried."""

    curator: CuratorProfile | None = None
    """How this model is run as the context curator, if it may be: the profile's ``curator`` table, only for an
    ``ollama`` profile. Omitted, the profile does not curate."""

    @model_validator(mode="before")
    @classmethod
    def _no_secrets(cls, data: Any) -> Any:
        return _refuse_secrets(data)

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not self.name.strip():
            raise ValueError("name must name a model")
        if self.revision is not None and not self.revision.strip():
            raise ValueError("revision must not be empty; omit it to accept any revision")
        if self.display_name is not None and not self.display_name.strip():
            raise ValueError("display_name must not be empty; omit it to show the profile's name")
        if self.provider_name is not None and not self.provider_name.strip():
            raise ValueError("provider_name must not be empty; omit it to show the protocol's name")
        if self.reasoning_field is not None and not self.reasoning_field.strip():
            raise ValueError("reasoning_field must not be empty; omit it not to send reasoning back")
        if self.max_output_tokens >= self.context_window:
            raise ValueError(
                f"max_output_tokens ({self.max_output_tokens}) must be less than context_window "
                f"({self.context_window}): a call holds the prompt too"
            )
        if self.curator is not None and self.provider is not LlmProvider.OLLAMA:
            raise ValueError(
                f"curator: only an Ollama model can curate; this profile's provider is {self.provider.value}"
            )
        return self


def profile_path(profile: str, directory: Path) -> Path:
    """The file ``profile`` names: a path to a ``.toml`` file, or a name in ``directory``."""
    candidate = Path(profile).expanduser()
    if candidate.suffix == ".toml" or len(candidate.parts) > 1:
        return candidate
    return directory / f"{profile}.toml"


def load_model_profile(profile: str, directory: Path) -> ModelProfile:
    """The profile ``profile`` (a name in ``directory``, or a path), validated. Raises ``ModelProfileError``."""
    path = profile_path(profile, directory)
    if not path.is_file():
        known = sorted(p.stem for p in directory.glob("*.toml")) if directory.is_dir() else []
        listed = f"; profiles in {directory}: {', '.join(known)}" if known else f"; {directory} has no profiles"
        raise ModelProfileError(f"model profile {profile!r} not found ({path}){listed}")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ModelProfileError(f"model profile {path} cannot be read: {error}") from error
    try:
        return ModelProfile.model_validate(data)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e['loc']) or 'profile'}: {e['msg'].removeprefix('Value error, ')}"
            for e in error.errors()
        )
        raise ModelProfileError(f"model profile {path} is invalid: {problems}") from error


def configured_profile(settings: Settings) -> ModelProfile:
    """The profile ``settings`` selects (``llm_profile`` in ``llm_profiles_dir``). Raises ``ModelProfileError`` when
    none is selected: there is no default model."""
    if settings.llm_profile is None:
        directory = settings.llm_profiles_dir
        known = sorted(p.stem for p in directory.glob("*.toml")) if directory.is_dir() else []
        listed = f": {', '.join(known)}" if known else f" (none in {directory})"
        raise ModelProfileError(f"no model profile selected: set YADA_LLM_PROFILE to a profile's name or path{listed}")
    return load_model_profile(settings.llm_profile, settings.llm_profiles_dir)
