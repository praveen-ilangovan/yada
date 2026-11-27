"""Talking to an Ollama server (local by default) over its HTTP API: what every Ollama provider shares.

A ``OllamaClient`` sends requests through a ``Transport`` (plain HTTP by default, a fake in tests)
and identifies models the way YADA does everywhere: a model must already be in the server's model
store (``ollama pull <model>``), since YADA never pulls one, so models live only where the user's
Ollama keeps them (``OLLAMA_MODELS``). Its digest from ``/api/tags`` is its revision, which a
configured revision pins (the full digest or a prefix of at least 12 hex digits, as ``ollama
list`` shows), and ``/api/show`` gives its capabilities and details.

Errors are Ollama's own (``OllamaError`` and its subclasses), with what to do about them; each
provider turns them into the errors of its contract (e.g. ``EmbeddingModelUnavailableError``).
"""

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from yada.exceptions import YadaException

DEFAULT_URL = "http://localhost:11434"
PROVIDER = "ollama"

Transport = Callable[[str, str, Mapping[str, Any] | None], Any]
"""Sends a request (method, API path, JSON body or ``None``) and returns the decoded JSON response.
Raises ``OllamaRequestError`` for an error response, ``OllamaUnreachableError`` if the server cannot
be reached and ``OllamaError`` for a response that is not JSON."""

_REVISION = re.compile(r"[0-9a-f]{12,64}")


class OllamaError(YadaException):
    """Talking to the Ollama server failed, or it answered with something unusable."""


class OllamaRequestError(OllamaError):
    """The Ollama server answered a request with an error."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"Ollama error {status}: {message}")
        self.status = status
        self.message = message


class OllamaUnreachableError(OllamaError):
    """The Ollama server cannot be reached."""


class OllamaModelUnavailableError(OllamaError):
    """The server does not have the model, or not its pinned revision."""


@dataclass(frozen=True, slots=True)
class OllamaModel:
    """A model as the server describes it."""

    name: str
    digest: str
    """The model's revision: the digest of its content (hex, without ``sha256:``)."""
    capabilities: frozenset[str]
    """What it can do, as ``/api/show`` says (e.g. ``completion``, ``tools``, ``thinking``, ``embedding``)."""
    details: dict[str, Any] = field(default_factory=dict)
    info: dict[str, Any] = field(default_factory=dict)

    def number(self, key: str) -> int | None:
        """``key`` (e.g. ``context_length``) from its details, or its ``<architecture>.key`` info."""
        value = self.details.get(key)
        if value is None:
            value = next((v for k, v in self.info.items() if k.endswith(f".{key}")), None)
        return value if isinstance(value, int) and value > 0 else None

    def properties(self) -> dict[str, str]:
        """What it is, for the record: family, size, quantization and format, where reported."""
        keys = ("family", "parameter_size", "quantization_level", "format")
        return {key: str(self.details[key]) for key in keys if self.details.get(key) not in (None, "")}


def model_tag(name: str) -> str:
    """``name`` with Ollama's default tag (``:latest``) when it has none."""
    return name if ":" in name.rsplit("/", 1)[-1] else f"{name}:latest"


def revision_pin(revision: str | None) -> str | None:
    """A configured revision as a hex digest prefix. Raises ``ValueError`` if it is not one."""
    if revision is None:
        return None
    if not _REVISION.fullmatch(revision.removeprefix("sha256:")):
        raise ValueError(f"an Ollama revision is a digest of 12 to 64 hex digits, not {revision!r}")
    return revision.removeprefix("sha256:")


class OllamaClient:
    """One Ollama server, and where in YADA's settings it and its model are configured."""

    def __init__(
        self,
        url: str,
        setting: str,
        timeout: float,
        transport: Transport | None = None,
        *,
        url_hint: str | None = None,
        model_hint: str | None = None,
    ) -> None:
        """``setting`` is the settings prefix of the model using it (e.g. ``"embedding"``), for messages: where its
        URL is set (``url_hint``, ``<setting>_url`` by default) and how to choose another model (``model_hint``,
        ``configure another <setting>_model`` by default)."""
        self.url = url.rstrip("/")
        self.setting = setting
        self.model_hint = model_hint or f"configure another {setting}_model"
        self.send: Transport = transport or http_transport(self.url, timeout, url_hint or f"{setting}_url")

    def model(self, name: str, revision: str | None) -> OllamaModel:
        """Model ``name`` (with its tag) as the server has it now: in its store, with the pinned
        revision if ``revision`` is given. Raises ``OllamaModelUnavailableError`` or ``OllamaError``."""
        tags = self.send("GET", "/api/tags", None)
        models = tags.get("models", []) if isinstance(tags, dict) else []
        entry = next((m for m in models if isinstance(m, dict) and m.get("name") == name), None)
        if entry is None:
            raise OllamaModelUnavailableError(self.missing(name))
        digest = str(entry.get("digest", "")).removeprefix("sha256:")
        if not _REVISION.fullmatch(digest):
            raise OllamaError(f"Ollama reports no digest for {name!r}")
        if revision is not None and not digest.startswith(revision):
            raise OllamaModelUnavailableError(
                f"Ollama at {self.url} has {name!r} revision {digest[:12]}, not the configured "
                f"{revision[:12]}; pull the pinned revision or change {self.setting}_model_revision"
            )
        try:
            shown = self.send("POST", "/api/show", {"model": name})
        except OllamaRequestError as error:
            if error.status == 404:  # removed in between
                raise OllamaModelUnavailableError(self.missing(name)) from error
            raise
        if not isinstance(shown, dict):
            raise OllamaError(f"Ollama described {name!r} with something that is not an object")
        return OllamaModel(
            name,
            digest,
            frozenset(str(c) for c in shown.get("capabilities", [])),
            dict(entry.get("details") or {}),
            dict(shown.get("model_info") or {}),
        )

    def missing(self, name: str) -> str:
        """Why model ``name`` cannot be used when the server does not have it, and what to do."""
        return (
            f"Ollama at {self.url} does not have {name!r}; YADA does not download models: "
            f"run `ollama pull {name}`, or {self.model_hint}"
        )


def http_transport(url: str, timeout: float, url_setting: str) -> Transport:
    """A ``Transport`` to the server at ``url`` over HTTP; ``url_setting`` names where it is configured."""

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
        except TimeoutError:
            raise OllamaError(f"Ollama at {url} did not answer within {timeout:g} seconds") from None
        except (URLError, OSError) as error:
            reason = getattr(error, "reason", error)
            raise OllamaUnreachableError(
                f"Ollama is not reachable at {url} ({reason}); start it (`ollama serve`) or set {url_setting}"
            ) from None
        except ValueError as error:
            raise OllamaError(f"Ollama sent a response that is not JSON: {error}") from None

    return send
