"""Model profiles: one language model's configuration, kept in a TOML file of its own.

A profile says which model YADA talks to and how (provider, name, revision, URL, sampling, reasoning, provider
options), and the **safe operating bounds** the model is run within: ``context_window``, the most tokens one call may
hold (prompt and response together; for Ollama, the window the model is loaded with), and ``max_output_tokens``, the
most one response may have. They are operating limits, chosen per model and possibly below what the model can take;
the agent's harness budgets every call within them (``yada.agent.budget``), with no further setting.

Profiles live in ``config/models/<name>.toml`` (``llm_profiles_dir``); ``llm_profile`` selects one by name or path. A
profile is independent of how it is used (investigation modes choose profiles; profiles know nothing of modes) and
never holds a secret: an API key is a setting (``llm_api_key``, from the environment), and a profile naming one is
refused.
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


class ModelProfile(BaseModel):
    """One model's configuration and safe operating bounds."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    provider: LlmProvider
    """Which provider runs the model."""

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

    @model_validator(mode="before")
    @classmethod
    def _no_secrets(cls, data: Any) -> Any:
        if isinstance(data, dict):
            secret = sorted(k for k in data if str(k).lower() in SECRET_KEYS)
            if secret:
                raise ValueError(
                    f"a profile never holds a secret ({', '.join(secret)}): set the API key in the environment "
                    "(YADA_LLM_API_KEY) or .env"
                )
        return data

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not self.name.strip():
            raise ValueError("name must name a model")
        if self.revision is not None and not self.revision.strip():
            raise ValueError("revision must not be empty; omit it to accept any revision")
        if self.reasoning_field is not None and not self.reasoning_field.strip():
            raise ValueError("reasoning_field must not be empty; omit it not to send reasoning back")
        if self.max_output_tokens >= self.context_window:
            raise ValueError(
                f"max_output_tokens ({self.max_output_tokens}) must be less than context_window "
                f"({self.context_window}): a call holds the prompt too"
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
