"""Embeddings: the contract every embedding provider fulfils, what a vector is made with, and provider selection.

YADA is model-agnostic: an ``Embedder`` turns texts into vectors with whatever model and
runtime the user configured, and says exactly which model that is (``EmbeddingModel``).
Callers depend only on ``Embedder``, never on a particular provider.

Vectors are only comparable when everything that shaped them is the same: the model (and its
exact revision), how it was run, and what was embedded. ``EmbeddingSpec`` records all of it
and identifies it (``EmbeddingSpec.id``), so vectors are always kept with the spec that made
them and vectors of different specs are never mixed.

YADA never downloads models: a provider uses a model already available to it, and reports
one that is not (``EmbeddingModelUnavailableError``) with what to do about it.
"""

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol, Self

from yada.exceptions import YadaException
from yada.ids import DocumentId, SpecId, UnitId, derived_id
from yada.settings import EmbeddingProvider, Settings


class EmbeddingError(YadaException):
    """Embedding failed, e.g. an input is too long for the model or the provider returned bad vectors."""


class EmbeddingModelUnavailableError(EmbeddingError):
    """The configured model cannot be used: the provider is unreachable, or does not have the model
    (or the pinned revision of it), or the model does not produce embeddings."""


@dataclass(frozen=True, slots=True)
class EmbeddingModel:
    """The model an ``Embedder`` uses, as its provider identifies it, and how it is run."""

    provider: str
    """The provider, as configured (e.g. ``"ollama"``)."""
    name: str
    """The model, as the provider names it (e.g. ``"qwen3-embedding:0.6b"``)."""
    revision: str
    """The provider's immutable identifier of the model's exact content (for Ollama, its digest)."""
    dimensions: int
    """The length of the vectors it produces."""
    max_input_tokens: int
    """The longest input, in the model's tokens, it is run with; longer inputs are errors."""
    properties: dict[str, str] = field(default_factory=dict)
    """What else the provider reports about it (e.g. family, size, quantization), for the record."""


class Embedder(Protocol):
    """Turns texts into vectors with one model."""

    def model(self) -> EmbeddingModel:
        """The model this embedder uses, checked with the provider now (not remembered): available,
        the pinned revision if one is configured, and an embedding model. Raises
        ``EmbeddingModelUnavailableError``."""
        ...

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        """One vector of ``model().dimensions`` numbers per text, in order. Texts are embedded as
        given (no instruction is added). Raises ``EmbeddingError`` (e.g. a text longer than
        ``max_input_tokens``) or ``EmbeddingModelUnavailableError``."""
        ...


@dataclass(frozen=True, slots=True)
class EmbeddingSpec:
    """Everything that shaped a set of vectors: compare vectors only under the same spec."""

    model: EmbeddingModel
    document_instruction: str
    """Put before each unit's text when it was embedded."""
    unit_rules: str
    """The version of the rules the embedded units were built by (``units.RULES_VERSION``)."""
    unit_token_budget: int
    unit_token_counter: str
    """The name of the function the unit budget was counted with."""

    @property
    def id(self) -> SpecId:
        """A digest of the whole spec: the same spec always has the same ID, any change another."""
        return derived_id(json.dumps(self.to_dict(), sort_keys=True))

    def to_dict(self) -> dict[str, Any]:
        """The spec as JSON-compatible data (``from_dict`` rebuilds it)."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """The spec ``to_dict`` gave ``data`` for. Raises ``ValueError`` if ``data`` is not one."""
        try:
            fields = {key: value for key, value in data.items() if key != "model"}
            return cls(model=EmbeddingModel(**data["model"]), **fields)
        except (KeyError, TypeError) as error:
            raise ValueError(f"not an embedding spec: {error}") from error


@dataclass(frozen=True, slots=True)
class UnitEmbedding:
    """The vector of one embedding unit (FEU): the unit is identified, not copied (see ``units``)."""

    unit_id: UnitId
    position: int
    """The unit's 0-based position among its document's units."""
    vector: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class DocumentEmbeddings:
    """A document's unit vectors, in document order, and the one spec they were all made with."""

    document_id: DocumentId
    spec: EmbeddingSpec
    units: tuple[UnitEmbedding, ...]


@dataclass(frozen=True, slots=True)
class QueryEmbedding:
    """A search query's vector, and the spec of the stored vectors it may be compared with."""

    query: str
    instruction: str
    """Put before the query when it was embedded."""
    spec: EmbeddingSpec
    vector: tuple[float, ...]


def create_embedder(settings: Settings) -> Embedder:
    """The embedding provider selected by ``settings.embedding_provider``, configured from ``settings``.

    Nothing is contacted until the embedder is used.
    """
    if settings.embedding_provider is EmbeddingProvider.OLLAMA:
        # Imported here: providers depend on this module for the contract above.
        from yada.providers.embeddings.ollama import OllamaEmbedder

        return OllamaEmbedder.from_settings(settings)
    raise EmbeddingError(f"embedding provider {settings.embedding_provider.value!r} is not implemented yet")
