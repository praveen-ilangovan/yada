"""Embeddings computed by an Ollama server (local by default), over its HTTP API.

The server, and how a model is found and identified, are ``yada.providers.ollama``'s: the model
must already be in the server's store (YADA never pulls it), its digest is its revision, and a
configured revision pins it. ``/api/show`` confirms the model produces embeddings, and gives its
vector length and context length; both are checked whenever ``model()`` is asked.

Embedding (``/api/embed``): inputs longer than ``max_input_tokens`` are errors, never truncated
(``truncate: false``); the model is run with that context (``num_ctx``), which also bounds its
memory; shorter vectors are requested with ``dimensions`` (models that support them return
their first dimensions, renormalized). Texts are sent ``batch_size`` at a time, and every
response is checked: one vector per text, each of the expected length and finite.
"""

import math
import re
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any, Self

from yada.embeddings import EmbeddingError, EmbeddingModel, EmbeddingModelUnavailableError
from yada.providers.ollama import (
    DEFAULT_URL,
    PROVIDER,
    OllamaClient,
    OllamaError,
    OllamaModelUnavailableError,
    OllamaRequestError,
    OllamaUnreachableError,
    Transport,
    model_tag,
    revision_pin,
)
from yada.settings import Settings

__all__ = ["OllamaEmbedder", "OllamaRequestError"]

_TOO_LONG = re.compile(r"exceeds the context length", re.IGNORECASE)


@contextmanager
def _as_embedding_errors() -> Iterator[None]:
    """Ollama's errors as the ``Embedder`` contract's."""
    try:
        yield
    except (OllamaUnreachableError, OllamaModelUnavailableError) as error:
        raise EmbeddingModelUnavailableError(str(error)) from error
    except OllamaError as error:
        raise EmbeddingError(str(error)) from error


class OllamaEmbedder:
    """Embeds texts with one model on an Ollama server."""

    def __init__(
        self,
        model: str,
        *,
        url: str = DEFAULT_URL,
        revision: str | None = None,
        dimensions: int | None = None,
        max_input_tokens: int = 2048,
        batch_size: int = 32,
        timeout: float = 600.0,
        transport: Transport | None = None,
    ) -> None:
        self._revision = revision_pin(revision)
        self._name = model_tag(model)
        self._client = OllamaClient(url, "embedding", timeout, transport)
        self._url = self._client.url
        self._send = self._client.send
        self._dimensions = dimensions
        self._max_input_tokens = max_input_tokens
        self._batch_size = batch_size

    @classmethod
    def from_settings(cls, settings: Settings) -> Self:
        return cls(
            settings.embedding_model,
            url=str(settings.embedding_url) if settings.embedding_url is not None else DEFAULT_URL,
            revision=settings.embedding_model_revision,
            dimensions=settings.embedding_dimensions,
            max_input_tokens=settings.embedding_max_input_tokens,
            batch_size=settings.embedding_batch_size,
        )

    def model(self) -> EmbeddingModel:
        with _as_embedding_errors():
            return self._resolve()  # asked each time: the server's models can change at any time

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        model = self.model()
        vectors: list[tuple[float, ...]] = []
        with _as_embedding_errors():
            for start in range(0, len(texts), self._batch_size):
                batch = list(texts[start : start + self._batch_size])
                vectors.extend(self._embed_batch(model, batch))
        return vectors

    def _embed_batch(self, model: EmbeddingModel, batch: list[str]) -> list[tuple[float, ...]]:
        request: dict[str, Any] = {
            "model": self._name,
            "input": batch,
            "truncate": False,
            "options": {"num_ctx": self._max_input_tokens},
        }
        if self._dimensions is not None:
            request["dimensions"] = self._dimensions
        try:
            response = self._send("POST", "/api/embed", request)
        except OllamaRequestError as error:
            if _TOO_LONG.search(error.message):
                raise EmbeddingError(
                    f"an input is longer than {self._max_input_tokens} tokens of {self._name}; "
                    "raise embedding_max_input_tokens or lower unit_token_budget"
                ) from error
            if error.status == 404:  # removed since it was checked
                raise EmbeddingModelUnavailableError(self._client.missing(self._name)) from error
            raise
        embeddings = response.get("embeddings") if isinstance(response, dict) else None
        if not isinstance(embeddings, list) or len(embeddings) != len(batch):
            got = len(embeddings) if isinstance(embeddings, list) else "no"
            raise EmbeddingError(f"Ollama returned {got} embeddings for {len(batch)} texts")
        vectors = []
        for vector in embeddings:
            if not (
                isinstance(vector, list)
                and len(vector) == model.dimensions
                and all(isinstance(x, int | float) and math.isfinite(x) for x in vector)
            ):
                raise EmbeddingError(f"Ollama returned a vector that is not {model.dimensions} finite numbers")
            vectors.append(tuple(float(x) for x in vector))
        return vectors

    def _resolve(self) -> EmbeddingModel:
        found = self._client.model(self._name, self._revision)
        if "embedding" not in found.capabilities:
            raise EmbeddingModelUnavailableError(f"{self._name!r} is not an embedding model")
        native = found.number("embedding_length")
        context = found.number("context_length")
        if native is None:
            raise EmbeddingError(f"Ollama does not report the vector length of {self._name!r}")
        if self._dimensions is not None and self._dimensions > native:
            raise EmbeddingModelUnavailableError(
                f"{self._name!r} produces {native}-dimension vectors; {self._dimensions} were configured"
            )
        if context is not None and self._max_input_tokens > context:
            raise EmbeddingModelUnavailableError(
                f"{self._name!r} takes at most {context} tokens; embedding_max_input_tokens is {self._max_input_tokens}"
            )
        properties = {**found.properties(), "native_dimensions": str(native)}
        return EmbeddingModel(
            PROVIDER, self._name, found.digest, self._dimensions or native, self._max_input_tokens, properties
        )
