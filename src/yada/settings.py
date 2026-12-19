"""Application configuration.

Settings are read from ``YADA_``-prefixed environment variables and from the
``.env`` file at the project root. Environment variables take precedence over
``.env``, and ``.env`` over defaults. The ``.env`` path is absolute, so the
working directory YADA is run from does not change its configuration.

Names in ``.env`` that are not YADA settings are ignored, so the file can be
shared with other tools; a misspelt ``YADA_`` name is ignored too.

Validation never creates directories or files, opens the database, or contacts
a storage service, an embedding provider or an LLM provider.
"""

from enum import StrEnum
from pathlib import Path
from typing import Any, Self

from pydantic import (
    AnyHttpUrl,
    AnyUrl,
    Field,
    PositiveInt,
    SecretStr,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
"""The repository root (``src/yada/settings.py`` → root), for a source checkout."""

ENV_FILE = PROJECT_ROOT / ".env"

DEFAULT_DATA_DIR = Path("~/.local/share/yada")
DEFAULT_MODELS_DIR = DEFAULT_DATA_DIR / "models"


class StorageProvider(StrEnum):
    """Where original documents are stored."""

    LOCAL = "local"
    """The local filesystem; ``storage_url`` is a ``file://`` URL."""
    S3 = "s3"
    """S3-compatible object storage (AWS S3, local or hosted MinIO); ``storage_url`` is ``s3://<bucket>[/<prefix>]``."""


class EmbeddingProvider(StrEnum):
    """What computes embeddings."""

    OLLAMA = "ollama"
    """A local (or reachable) Ollama server; ``embedding_url`` defaults to ``http://localhost:11434``."""


class CurationMethod(StrEnum):
    """How a curated history is made to fit, once the curator has selected the relevant events."""

    CONDENSATION = "condensation"
    """The default: the selected events, as stored, condensed by the curator's model while they exceed the budget."""
    ASSEMBLY = "assembly"
    """Experimental (2026-12-19): the selected events, verbatim, the most recent that fit, and a directory of the rest
    (``yada.agent.assembly``); no model call."""


class LlmProvider(StrEnum):
    """What runs the language model YADA reasons with."""

    OLLAMA = "ollama"
    """A local (or reachable) Ollama server; a profile's ``url`` defaults to ``http://localhost:11434``."""
    OPENAI_COMPATIBLE = "openai_compatible"
    """A service with an OpenAI-compatible Chat Completions API (OpenAI, OpenRouter, vLLM, ...); a profile's ``url``
    is its base URL with the API version (defaults to ``https://api.openai.com/v1``), ``llm_api_key`` its key."""
    OPENAI_RESPONSES = "openai_responses"
    """OpenAI's Responses API, for reasoning models that call tools (which its Chat Completions API refuses);
    configured as ``openai_compatible`` is, except a profile's ``seed``, which it does not take."""


class LlmOutputLimitParameter(StrEnum):
    """How an OpenAI-compatible request sets the output limit."""

    MAX_TOKENS = "max_tokens"
    """What compatible services take."""
    MAX_COMPLETION_TOKENS = "max_completion_tokens"
    """What OpenAI's API takes (its reasoning models refuse ``max_tokens``)."""


class LlmReasoningEffort(StrEnum):
    """How much a reasoning model reasons, as OpenAI's Chat Completions API takes it (``reasoning_effort``). Which
    levels a model accepts varies: some refuse ``none``, older ones lack ``xhigh`` and ``max``."""

    NONE = "none"
    MINIMAL = "minimal"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    XHIGH = "xhigh"
    MAX = "max"


class VectorSearchProvider(StrEnum):
    """What searches stored vectors."""

    EXACT = "exact"
    """Exact cosine similarity over the stored vectors, in the database: no index."""


class LexicalSearchProvider(StrEnum):
    """What searches the stored units' text for words."""

    FTS5 = "fts5"
    """SQLite's FTS5 full-text index, kept with the units in the database (SQLite only)."""


class InvestigationMemoryProvider(StrEnum):
    """What keeps an investigation's findings, questions and examined content."""

    JOURNAL = "journal"
    """A journal of changes, recorded in the session's event log and replayed from it."""


DEFAULT_QUERY_INSTRUCTION = "Instruct: Given a search query, retrieve passages from documents that answer it\nQuery:"
"""Qwen3-Embedding's query format (``Instruct: <task>\\nQuery:<query>``), with a task for searching documents."""


def _absolute_data_dir(value: str | Path, setting: str = "data_dir") -> Path:
    try:
        path = Path(value).expanduser()
    except RuntimeError as error:  # e.g. "~unknown-user/..."
        raise ValueError(f"{setting} {str(value)!r} cannot be expanded: {error}") from error
    if not path.is_absolute():
        raise ValueError(
            f"{setting} must be absolute or start with '~', got {str(value)!r}: "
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

    models_dir: Path = DEFAULT_MODELS_DIR
    """Where YADA's local model files are kept (the PDF layout model). Independent of ``data_dir``: changing
    ``data_dir`` does not move it. Defaults to ``~/.local/share/yada/models``."""

    database_url: str = ""  # replaced by the derived default before validation
    """SQLAlchemy URL of YADA's database, such as ``postgresql://user@host/yada``.
    Defaults to the SQLite database ``sqlite:///<data_dir>/yada.db``; a SQLite
    database must be an absolute file path."""

    storage_provider: StorageProvider = StorageProvider.LOCAL

    storage_url: AnyUrl | None = None
    """Where original documents are stored. For ``local`` it defaults to
    ``<data_dir>/documents``; for ``s3`` it is required."""

    storage_endpoint: AnyHttpUrl | None = None
    """Endpoint of an S3-compatible service such as MinIO. When omitted, the S3
    provider resolves its standard endpoint."""

    unit_token_budget: PositiveInt = 512
    """The token budget of an embedding unit (FEU), as YADA estimates tokens."""

    embedding_provider: EmbeddingProvider = EmbeddingProvider.OLLAMA

    embedding_model: str = "qwen3-embedding:0.6b"
    """The model, as the provider names it. YADA never downloads it: it must already be
    available to the provider (for Ollama: ``ollama pull <model>``)."""

    embedding_model_revision: str | None = None
    """Pins the model's exact revision as the provider identifies it (for Ollama, its digest
    or a prefix of at least 12 hex digits). Embedding fails if the available model is another
    revision. When omitted, whichever revision is available is used, and recorded."""

    embedding_url: AnyHttpUrl | None = None
    """Where the provider's server is; each provider has a local default."""

    embedding_dimensions: PositiveInt | None = None
    """The length of the vectors, for models that can produce shorter ones (e.g. Qwen3-Embedding);
    the model's own length when omitted."""

    embedding_max_input_tokens: PositiveInt = 2048
    """The longest input, in the model's tokens, the model is run with; a longer one is an
    error, never silently truncated. Must exceed ``unit_token_budget``."""

    embedding_document_instruction: str = ""
    """Text put before each unit's text when it is embedded (some models expect an instruction
    for documents; Qwen3-Embedding expects one for queries only)."""

    embedding_batch_size: PositiveInt = 32
    """How many texts are sent to the provider at once."""

    embedding_query_instruction: str = DEFAULT_QUERY_INSTRUCTION
    """Text put before a search query when it is embedded; instruction-aware models (e.g.
    Qwen3-Embedding) retrieve markedly better with one. Empty for models that take none."""

    vector_search_provider: VectorSearchProvider = VectorSearchProvider.EXACT

    lexical_search_provider: LexicalSearchProvider = LexicalSearchProvider.FTS5

    investigation_memory_provider: InvestigationMemoryProvider = InvestigationMemoryProvider.JOURNAL

    read_size_limit: PositiveInt = 16_000
    """The most content one bounded read returns by default: characters of text content, bytes
    of binary content. A request can ask for another limit."""

    read_block_limit: PositiveInt = 200
    """The most blocks one bounded read returns by default (blocks without content count too)."""

    llm_profile: str | None = None
    """The model YADA reasons with: a model profile's name in ``llm_profiles_dir`` (``<name>.toml``) or a path to
    one. The profile holds the model's configuration and safe bounds (``yada.model_profile``). There is no default:
    asking the agent needs one selected (``YADA_LLM_PROFILE``)."""

    llm_profiles_dir: Path = PROJECT_ROOT / "config" / "models"
    """Where model profiles are kept."""

    llm_api_key: SecretStr | None = None
    """The key an ``openai_compatible`` or ``openai_responses`` service is called with (a bearer token); never
    logged or recorded, and never in a profile. Set it in the environment (``YADA_LLM_API_KEY``) or ``.env``, not in
    code. A local server may need none."""

    agent_max_steps: PositiveInt = 8
    """The most model calls one run of an investigation makes; at the limit it pauses, resumable (each resumed run has
    the same allowance). Raise it for long investigations, e.g. reading whole documents."""

    curator_provider: LlmProvider = LlmProvider.OLLAMA
    """The protocol the curator is run over: ``ollama`` (the default) or ``openai_responses`` (called with
    ``llm_api_key``)."""

    curator_model: str = "gemma4:31b"
    """The model (served by Ollama at ``curator_url``, or by ``curator_provider``) that curates the history when the
    model's context does not hold it (``yada.agent.context``: the one context workflow; compaction only if curating
    fails)."""

    curator_url: str = "http://localhost:11434"
    """The Ollama server the curator model is served by; for ``openai_responses``, used only when set (OpenAI's API
    otherwise)."""

    curator_reasoning_effort: LlmReasoningEffort | None = None
    """For an ``openai_responses`` curator: how much it reasons (the model's default when unset)."""

    curator_call_log: Path | None = None
    """When set, every curator call of an ``openai_responses`` curator is appended to this file, one JSON object per
    line (its stage, step, timing, tokens and output), so that curation can be assessed apart from investigation."""

    curation_method: CurationMethod = CurationMethod.CONDENSATION
    """How a curated history is made to fit: ``condensation`` (the default) or ``assembly`` (experimental: verbatim
    events and a directory, ``yada.agent.assembly``). Selection is the same for both."""

    curator_context_window: PositiveInt = 262_144
    """The context window the curator model is loaded with (Ollama's ``num_ctx``)."""

    curator_max_output_tokens: PositiveInt = 24_000
    """The most tokens one curator call may generate, its thinking included (Ollama's ``num_predict``)."""

    curator_timeout: float = Field(default=3600, gt=0)
    """Seconds one curator call may take."""

    agent_search_results: PositiveInt = 5
    """How many passages an agent search returns when the model does not say."""

    agent_search_results_max: PositiveInt = 20
    """The most passages the model may ask one search for."""

    agent_documents_listed: PositiveInt = 20
    """How many documents one part of ``list_documents`` holds when the model does not say."""

    agent_documents_listed_max: PositiveInt = 100
    """The most documents the model may ask one part of ``list_documents`` to hold."""

    agent_children_listed: PositiveInt = 120
    """How many blocks one part of ``navigate_document``'s children holds when the model does not say."""

    agent_children_listed_max: PositiveInt = 240
    """The most blocks the model may ask one part of ``navigate_document``'s children to hold."""

    agent_preview_chars: PositiveInt = 120
    """How much of a block's or a note's text a tool's preview shows, in characters."""

    agent_blocks_listed: PositiveInt = 120
    """How many blocks one part of ``list_blocks`` holds when the model does not say."""

    agent_blocks_listed_max: PositiveInt = 240
    """The most blocks the model may ask one part of ``list_blocks`` to hold."""

    agent_feus_listed: PositiveInt = 5
    """How many FEUs one part of ``list_feus`` holds when the model does not say."""

    agent_feus_listed_max: PositiveInt = 20
    """The most FEUs the model may ask one part of ``list_feus`` to hold."""

    agent_sections_found: PositiveInt = 20
    """How many sections one part of ``search_sections`` holds when the model does not say."""

    agent_sections_found_max: PositiveInt = 100
    """The most sections the model may ask one part of ``search_sections`` to hold."""

    agent_sections_listed: PositiveInt = 120
    """How many sections one part of ``list_sections`` holds when the model does not say."""

    agent_sections_listed_max: PositiveInt = 240
    """The most sections the model may ask one part of ``list_sections`` to hold."""

    agent_coverage_listed: PositiveInt = 120
    """How many rows (documents, sections or stretches) one part of ``read_coverage`` holds when the model does not
    say."""

    agent_coverage_listed_max: PositiveInt = 240
    """The most rows the model may ask one part of ``read_coverage`` to hold."""

    agent_events_listed: PositiveInt = 20
    """How many events one part of ``list_events`` holds when the model does not say."""

    agent_events_listed_max: PositiveInt = 100
    """The most events the model may ask one part of ``list_events`` to hold."""

    agent_events_found: PositiveInt = 20
    """How many events one part of ``search_events`` holds when the model does not say."""

    agent_events_found_max: PositiveInt = 100
    """The most events the model may ask one part of ``search_events`` to hold."""

    agent_notes_listed: PositiveInt = 20
    """How many notes one part of ``list_notes`` or ``search_notes`` holds when the model does not say."""

    agent_notes_listed_max: PositiveInt = 100
    """The most notes the model may ask one part of ``list_notes`` or ``search_notes`` to hold."""

    agent_note_chars_max: PositiveInt = 4000
    """The longest note text the model may keep, in characters; a longer one is refused, never cut."""

    agent_note_title_chars_max: PositiveInt = 120
    """The longest note title, in characters; a longer one is refused, never cut."""

    agent_read_chars: PositiveInt = 6000
    """How much content one part of an agent read holds when the model does not say, in characters."""

    agent_read_chars_max: PositiveInt = 24_000
    """The most content the model may ask one part of a read to hold, in characters. The agent holds it to about
    half an agent call's prompt budget (two characters per prompt token), so a read always fits with room to spare."""

    agent_read_before_max: PositiveInt = 20
    """The most blocks of preceding context the model may ask ``read_document`` to start with (its default is 0)."""

    @field_validator("embedding_model")
    @classmethod
    def _check_model(cls, value: str, info: ValidationInfo) -> str:
        if not value.strip():
            raise ValueError(f"{info.field_name} must name a model")
        return value

    @field_validator("embedding_model_revision")
    @classmethod
    def _check_model_revision(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is not None and not value.strip():
            raise ValueError(f"{info.field_name} must not be empty; omit it to accept any revision")
        return value

    @field_validator("data_dir", "models_dir", mode="before")
    @classmethod
    def _resolve_data_dir(cls, value: Any, info: ValidationInfo) -> Any:
        return _absolute_data_dir(value, str(info.field_name)) if isinstance(value, str | Path) else value

    @field_validator("database_url")
    @classmethod
    def _check_database_url(cls, value: str) -> str:
        try:
            url = make_url(value)
        except ArgumentError as error:
            raise ValueError(f"database_url {value!r} is not a valid database URL") from error
        if url.get_backend_name() == "sqlite" and not (url.database and Path(url.database).is_absolute()):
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
    def _check_embedding_input(self) -> Self:
        if self.unit_token_budget >= self.embedding_max_input_tokens:
            raise ValueError(
                f"embedding_max_input_tokens ({self.embedding_max_input_tokens}) must exceed unit_token_budget "
                f"({self.unit_token_budget}): YADA's token estimate is approximate"
            )
        return self

    @model_validator(mode="after")
    def _check_agent_budgets(self) -> Self:
        if self.agent_search_results > self.agent_search_results_max:
            raise ValueError(
                f"agent_search_results ({self.agent_search_results}) must not exceed agent_search_results_max "
                f"({self.agent_search_results_max})"
            )
        if self.agent_documents_listed > self.agent_documents_listed_max:
            raise ValueError(
                f"agent_documents_listed ({self.agent_documents_listed}) must not exceed agent_documents_listed_max "
                f"({self.agent_documents_listed_max})"
            )
        if self.agent_children_listed > self.agent_children_listed_max:
            raise ValueError(
                f"agent_children_listed ({self.agent_children_listed}) must not exceed agent_children_listed_max "
                f"({self.agent_children_listed_max})"
            )
        if self.agent_blocks_listed > self.agent_blocks_listed_max:
            raise ValueError(
                f"agent_blocks_listed ({self.agent_blocks_listed}) must not exceed agent_blocks_listed_max "
                f"({self.agent_blocks_listed_max})"
            )
        if self.agent_feus_listed > self.agent_feus_listed_max:
            raise ValueError(
                f"agent_feus_listed ({self.agent_feus_listed}) must not exceed agent_feus_listed_max "
                f"({self.agent_feus_listed_max})"
            )
        if self.agent_sections_found > self.agent_sections_found_max:
            raise ValueError(
                f"agent_sections_found ({self.agent_sections_found}) must not exceed agent_sections_found_max "
                f"({self.agent_sections_found_max})"
            )
        if self.agent_sections_listed > self.agent_sections_listed_max:
            raise ValueError(
                f"agent_sections_listed ({self.agent_sections_listed}) must not exceed agent_sections_listed_max "
                f"({self.agent_sections_listed_max})"
            )
        for name in ("events_listed", "events_found"):
            default, maximum = getattr(self, f"agent_{name}"), getattr(self, f"agent_{name}_max")
            if default > maximum:
                raise ValueError(f"agent_{name} ({default}) must not exceed agent_{name}_max ({maximum})")
        if self.agent_notes_listed > self.agent_notes_listed_max:
            raise ValueError(
                f"agent_notes_listed ({self.agent_notes_listed}) must not exceed agent_notes_listed_max "
                f"({self.agent_notes_listed_max})"
            )
        if self.agent_coverage_listed > self.agent_coverage_listed_max:
            raise ValueError(
                f"agent_coverage_listed ({self.agent_coverage_listed}) must not exceed agent_coverage_listed_max "
                f"({self.agent_coverage_listed_max})"
            )
        if self.agent_read_chars > self.agent_read_chars_max:
            raise ValueError(
                f"agent_read_chars ({self.agent_read_chars}) must not exceed agent_read_chars_max "
                f"({self.agent_read_chars_max})"
            )
        return self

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
