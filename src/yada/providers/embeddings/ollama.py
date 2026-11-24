"""Embeddings computed by an Ollama server (local by default), over its HTTP API.

The model must already be in the server's model store (``ollama pull <model>``): YADA never
pulls it, so models live only where the user's Ollama keeps them (``OLLAMA_MODELS``).

Identity is checked whenever ``model()`` is asked (two small requests): the model's digest
from ``/api/tags`` is its revision, and a configured revision pins it (the full digest or a
prefix of at least 12 hex digits, as ``ollama list`` shows). ``/api/show`` confirms the model
produces embeddings, and gives its vector length and context length.

Embedding (``/api/embed``): inputs longer than ``max_input_tokens`` are errors, never truncated
(``truncate: false``); the model is run with that context (``num_ctx``), which also bounds its
memory; shorter vectors are requested with ``dimensions`` (models that support them return
their first dimensions, renormalized). Texts are sent ``batch_size`` at a time, and every
response is checked: one vector per text, each of the expected length and finite.
"""

import json
import math
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Self
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from yada.embeddings import EmbeddingError, EmbeddingModel, EmbeddingModelUnavailableError
from yada.settings import Settings

DEFAULT_URL = "http://localhost:11434"
PROVIDER = "ollama"

Transport = Callable[[str, str, Mapping[str, Any] | None], Any]
"""Sends a request (method, API path, JSON body or ``None``) and returns the decoded JSON response.
Raises ``OllamaRequestError`` for an error response and ``EmbeddingModelUnavailableError`` if the
server cannot be reached."""

_REVISION = re.compile(r"[0-9a-f]{12,64}")
_TOO_LONG = re.compile(r"exceeds the context length", re.IGNORECASE)


class OllamaRequestError(EmbeddingError):
    """The Ollama server answered a request with an error."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"Ollama error {status}: {message}")
        self.status = status
        self.message = message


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
        if revision is not None and not _REVISION.fullmatch(revision.removeprefix("sha256:")):
            raise ValueError(f"an Ollama revision is a digest of 12 to 64 hex digits, not {revision!r}")
        self._name = model if ":" in model.rsplit("/", 1)[-1] else f"{model}:latest"  # Ollama's default tag
        self._url = url.rstrip("/")
        self._revision = revision.removeprefix("sha256:") if revision is not None else None
        self._dimensions = dimensions
        self._max_input_tokens = max_input_tokens
        self._batch_size = batch_size
        self._send = transport or _http(self._url, timeout)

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
        return self._resolve()  # asked each time: the server's models can change at any time

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        model = self.model()
        vectors: list[tuple[float, ...]] = []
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
                raise EmbeddingModelUnavailableError(self._missing()) from error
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
        tags = self._send("GET", "/api/tags", None)
        entry = next((m for m in tags.get("models", []) if m.get("name") == self._name), None)
        if entry is None:
            raise EmbeddingModelUnavailableError(self._missing())
        digest = str(entry.get("digest", "")).removeprefix("sha256:")
        if not _REVISION.fullmatch(digest):
            raise EmbeddingError(f"Ollama reports no digest for {self._name!r}")
        if self._revision is not None and not digest.startswith(self._revision):
            raise EmbeddingModelUnavailableError(
                f"Ollama at {self._url} has {self._name!r} revision {digest[:12]}, not the configured "
                f"{self._revision[:12]}; pull the pinned revision or change embedding_model_revision"
            )
        try:
            shown = self._send("POST", "/api/show", {"model": self._name})
        except OllamaRequestError as error:
            if error.status == 404:
                raise EmbeddingModelUnavailableError(self._missing()) from error
            raise
        if "embedding" not in shown.get("capabilities", []):
            raise EmbeddingModelUnavailableError(f"{self._name!r} is not an embedding model")
        details: dict[str, Any] = entry.get("details", {})
        info: dict[str, Any] = shown.get("model_info", {})
        native = _number(details, info, "embedding_length")
        context = _number(details, info, "context_length")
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
        properties = {
            key: str(details[key])
            for key in ("family", "parameter_size", "quantization_level", "format")
            if details.get(key) not in (None, "")
        }
        properties["native_dimensions"] = str(native)
        return EmbeddingModel(
            PROVIDER,
            self._name,
            digest,
            self._dimensions or native,
            self._max_input_tokens,
            properties,
        )

    def _missing(self) -> str:
        return (
            f"Ollama at {self._url} does not have {self._name!r}; YADA does not download models: "
            f"run `ollama pull {self._name}`, or configure another embedding_model"
        )


def _number(details: Mapping[str, Any], info: Mapping[str, Any], key: str) -> int | None:
    """``key`` (e.g. ``embedding_length``) from a model's details, or its ``<architecture>.key`` info."""
    value = details.get(key)
    if value is None:
        value = next((v for k, v in info.items() if k.endswith(f".{key}")), None)
    return value if isinstance(value, int) and value > 0 else None


def _http(url: str, timeout: float) -> Transport:
    def send(method: str, path: str, body: Mapping[str, Any] | None) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        request = Request(f"{url}{path}", data=data, method=method, headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except HTTPError as error:
            raw = error.read().decode("utf-8", "replace")
            try:
                message = str(json.loads(raw).get("error", raw))
            except (ValueError, AttributeError):
                message = raw
            raise OllamaRequestError(error.code, message.strip()[:500]) from None
        except (URLError, OSError) as error:
            reason = getattr(error, "reason", error)
            raise EmbeddingModelUnavailableError(
                f"Ollama is not reachable at {url} ({reason}); start it (`ollama serve`) or set embedding_url"
            ) from None
        except ValueError as error:
            raise EmbeddingError(f"Ollama sent a response that is not JSON: {error}") from None

    return send
