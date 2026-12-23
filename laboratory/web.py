"""Web search and webpage reading for the investigator (Experiment 017, condition C), performed on the host.

The session's container keeps ``--network none``. These two tools are offered beside ``bash`` and ``python``; when the
model calls one, the harness (this module) performs the request on the host and returns the result as the tool's
result. Nothing reaches the container.

**``web_search(query, count=5)``:** Tavily's search API (``tavily_searcher``: the official SDK, basic mode, 1 credit a
search, the key from ``TAVILY_API_KEY`` and never recorded), at most 10 results: title, URL and snippet, each cut to a
bound. Each search's reported credit cost is recorded (``WebBroker.credits``). DuckDuckGo through ``ddgs``
(``duckduckgo_searcher``) is kept, unused: it refused automated queries from this machine (HTTP 202, 2026-12-23).
Respecting the provider:
- a provider with a search page (DuckDuckGo) has its ``robots.txt`` checked as page reads check theirs;
- searches are paced across the whole run (``PACER``): at least 5 s apart; after a throttled reply (Tavily: HTTP 429;
  DuckDuckGo: HTTP 202, 403, 429 or 503, or a challenge page), a pause of 60 s that doubles up to 10 minutes until
  a search succeeds. A search that would wait more than 5 minutes is not sent;
- a throttled or failed search comes back to the model as an error result, never as "no results".

**``web_read(url, offset=0)``:** the readable text of one HTML or plain-text page, 16,384 bytes at a time from the
character ``offset``, with its full length. Only URLs **discovered in this session** can be read: a search result's
URL, or a link on a page read earlier in the session (a provenance chain). Safe fetching:
- ``http`` and ``https`` only, ports 80 and 443, no credentials in the URL;
- the host name is resolved, and every address must be globally routable (no loopback, private, link-local, CGNAT,
  multicast, reserved or unique-local address); the connection goes to the checked address, so DNS cannot be
  rebound between check and use;
- at most 5 redirects, each checked again;
- GET only; no cookies, credentials or proxies; a generic User-Agent;
- 20 seconds per request; 5 MB per body (more is not read); ``robots.txt`` respected; one request per second per host.

**Budgets:** 30 searches and 60 reads per session; failed calls count. Errors come back as text results, as
``llm_query``'s do, never as exceptions.

**Every result is labelled** as external web content, with its source and retrieval time.

**Every call is recorded** (``WebBroker.records``): the arguments, outcome, the exact text shown to the model, and for
reads the redirect chain (URLs, addresses, statuses, selected headers), the raw body's SHA-256 and size, and the
extracted text; the raw bodies (pages, and the provider's results pages) are kept in ``WebCall.body`` for the runner
to store.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import http.client
import ipaddress
import os
import socket
import ssl
import time
import urllib.parse
import urllib.robotparser
import zlib
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from typing import Any

from laboratory.agent import Command
from yada.llm import ToolCall, ToolSpec

USER_AGENT = "Mozilla/5.0 (compatible; research-laboratory-reader/1.0)"
MAX_SEARCHES, MAX_READS = 30, 60
MAX_RESULTS, DEFAULT_RESULTS = 10, 5
QUERY_CHARS, TITLE_CHARS, SNIPPET_CHARS = 400, 200, 500
PAGE_BYTES = 16_384
BODY_BYTES = 5 * 1024 * 1024
TIMEOUT = 20.0
MAX_REDIRECTS = 5
HOST_INTERVAL = 1.0
CONTENT_TYPES = {"text/html", "application/xhtml+xml", "text/plain"}
KEPT_HEADERS = ("content-type", "content-length", "content-encoding", "location", "last-modified", "date", "server")


class Refused(Exception):
    """A request the broker will not make, with the reason shown to the model."""


# --- addresses and URLs ---------------------------------------------------------------------------------------------


def address_allowed(address: str) -> bool:
    """Only globally routable unicast addresses (IPv4-mapped IPv6 is judged by its IPv4 address)."""
    ip = ipaddress.ip_address(address.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return bool(ip.is_global) and not ip.is_multicast and not ip.is_reserved


def normalise(url: str) -> str:
    """The URL as the provenance chain compares it: scheme and host lower-cased, default port and fragment dropped."""
    parts = urllib.parse.urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    port = parts.port
    netloc = host if port in (None, 80 if parts.scheme == "http" else 443) else f"{host}:{port}"
    return urllib.parse.urlunsplit((parts.scheme.lower(), netloc, parts.path or "/", parts.query, ""))


def check_url(url: str) -> urllib.parse.SplitResult:
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError as error:
        raise Refused(f"the URL is not valid ({error})") from None
    if parts.scheme not in ("http", "https"):
        raise Refused("only http and https URLs can be read")
    if parts.username or parts.password:
        raise Refused("URLs with credentials cannot be read")
    if not parts.hostname:
        raise Refused("the URL has no host")
    if port not in (None, 80, 443):
        raise Refused("only ports 80 and 443 can be used")
    if parts.hostname.lower() in ("localhost", "host.docker.internal") or parts.hostname.lower().endswith(".local"):
        raise Refused("local hosts cannot be read")
    return parts


def resolve(host: str, port: int) -> list[str]:
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return sorted({str(info[4][0]) for info in infos})


# --- the HTTP transport: one request to a checked address -----------------------------------------------------------


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes
    truncated: bool  # the body exceeded BODY_BYTES and the rest was not read


Transport = Callable[[str, str, int, str, str, float], Response]  # scheme, host, port, address, target, timeout


def http_transport(scheme: str, host: str, port: int, address: str, target: str, timeout: float) -> Response:
    """GET ``target`` from ``host``, connecting to the already-checked ``address`` (TLS verified against ``host``)."""
    sock = socket.create_connection((address, port), timeout=timeout)
    try:
        connection: http.client.HTTPConnection
        if scheme == "https":
            context = ssl.create_default_context()
            sock = context.wrap_socket(sock, server_hostname=host)
            connection = http.client.HTTPSConnection(host, port, timeout=timeout, context=context)
        else:
            connection = http.client.HTTPConnection(host, port, timeout=timeout)
        connection.sock = sock
        connection.request(
            "GET",
            target,
            headers={
                "User-Agent": USER_AGENT,
                "Accept-Encoding": "gzip, deflate",
                "Accept": "text/html, application/xhtml+xml, text/plain;q=0.9",
            },
        )
        response = connection.getresponse()
        body = response.read(BODY_BYTES + 1)
        return Response(response.status, {k.lower(): v for k, v in response.getheaders()}, body[:BODY_BYTES],
                        len(body) > BODY_BYTES)  # fmt: skip
    finally:
        sock.close()


# --- text extraction ------------------------------------------------------------------------------------------------

SKIPPED = {"script", "style", "noscript", "template", "svg", "head", "iframe", "object"}
BLOCKS = {
    "p",
    "div",
    "section",
    "article",
    "header",
    "footer",
    "li",
    "tr",
    "br",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "pre",
    "blockquote",
    "table",
    "ul",
    "ol",
    "dd",
    "dt",
    "hr",
    "main",
    "nav",
    "aside",
    "figure",
}


class _Extractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.links: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in SKIPPED:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)
        if tag in BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIPPED and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False
        if tag in BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)


def extract(body: bytes, content_type: str, charset: str | None) -> tuple[str, str, list[str]]:
    """(title, readable text, links) of a page."""
    text = body.decode(charset or "utf-8", errors="replace")
    if content_type == "text/plain":
        return "", text, []
    parser = _Extractor()
    parser.feed(text)
    parser.close()
    lines = [" ".join(line.split()) for line in "".join(parser.parts).splitlines()]
    readable = "\n".join(line for line in lines if line)
    return " ".join(parser.title.split()), readable, parser.links


def decode_body(body: bytes, encoding: str | None) -> bytes:
    if encoding in (None, "", "identity"):
        return body
    if encoding == "gzip":
        return zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(body, BODY_BYTES)
    if encoding == "deflate":
        return zlib.decompressobj().decompress(body, BODY_BYTES)
    raise Refused(f"the page uses an unsupported content encoding ({encoding})")


def page_slice(text: str, offset: int) -> tuple[str, int]:
    """Up to PAGE_BYTES of UTF-8 from character ``offset``, cut at a character boundary; and its end offset."""
    chunk = text[offset : offset + PAGE_BYTES].encode("utf-8")[:PAGE_BYTES].decode("utf-8", errors="ignore")
    return chunk, offset + len(chunk)


# --- the broker -----------------------------------------------------------------------------------------------------


@dataclass
class WebCall:
    """One web_search or web_read call."""

    number: int
    at: str
    response: int | None  # the investigator response that made it
    tool: str
    arguments: dict[str, Any]
    outcome: str = "ok"  # ok, refused, budget_exhausted, error
    shown: str = ""  # exactly what the model received
    message: str | None = None
    seconds: float = 0.0
    details: dict[str, Any] = field(default_factory=dict)  # search: raw API response; read: chain, sizes, text
    body: bytes | None = None  # read: the raw body as received (kept by the runner, not in as_record)

    def as_record(self) -> dict[str, Any]:
        record = asdict(self)
        record.pop("body")
        return record


class Throttled(Exception):
    """The search provider is limiting requests (an HTTP status or a challenge page saying so)."""


class ProviderError(Exception):
    """The search provider answered, but not with a results page."""


@dataclass
class SearchReply:
    status: int
    results: list[dict[str, str]]  # title, url, snippet, as the provider gave them
    page: bytes  # the provider's page or JSON reply as received
    credits: int | None = None  # the provider's reported cost of this request (Tavily), when it reports one


Searcher = Callable[[str, int], SearchReply]  # (query, count) -> the provider's reply; raises Throttled, ProviderError
THROTTLE_STATUSES = {202, 403, 429, 503}
CHALLENGE_MARKERS = ("anomaly-modal", "Unfortunately, bots use DuckDuckGo too", "challenge-form")
NO_RESULTS_MARKERS = ("No results.", "no-results")


def duckduckgo_searcher(timeout: float = TIMEOUT) -> Searcher:
    """DuckDuckGo's HTML results, through the ``ddgs`` package's DuckDuckGo engine (no key, no account).

    ``ddgs``'s own request (``html.duckduckgo.com/html/``, its payload and browser impersonation) and parsing are
    used, one engine only, with no proxy. The engine is called directly, rather than through ``DDGS.text``, because
    ``DDGS.text`` reports a refused or throttled request as "No results found": here the HTTP status and a challenge
    page are told apart from an empty result."""
    from ddgs.engines.duckduckgo import Duckduckgo

    engine = Duckduckgo(proxy=None, timeout=int(timeout), verify=True)

    def search(query: str, count: int) -> SearchReply:
        payload = engine.build_payload(query=query, region="us-en", safesearch="moderate", timelimit=None)
        response = engine.http_client.request("POST", engine.search_url, data=payload)
        page, text = bytes(response.content), str(response.text)
        if response.status_code in THROTTLE_STATUSES or any(m in text for m in CHALLENGE_MARKERS):
            raise Throttled(f"HTTP {response.status_code}")
        if response.status_code != 200:
            raise ProviderError(f"HTTP {response.status_code}")
        found = engine.post_extract_results(engine.extract_results(text))
        results = [{"title": r.title, "url": r.href, "snippet": r.body} for r in found if r.href][:count]
        if not results and not any(m in text for m in NO_RESULTS_MARKERS):
            raise ProviderError("the page holds neither results nor a no-results notice")
        return SearchReply(response.status_code, results, page)

    search.url = engine.search_url  # type: ignore[attr-defined]  # for the robots.txt check
    search.provider = "DuckDuckGo (ddgs " + _ddgs_version() + ")"  # type: ignore[attr-defined]
    return search


TAVILY_KEY = "TAVILY_API_KEY"


def tavily_searcher(key: str | None = None, timeout: float = TIMEOUT) -> Searcher:
    """Tavily's search API through its official SDK (``tavily-python``), in basic mode (1 credit per search).

    The key comes from ``TAVILY_API_KEY`` and is required: the SDK's keyless mode is never used, so every search is on
    the account and counted. Each request asks for its own credit cost (``include_usage``), which the broker records.
    No answer, raw content or images are requested. A 429 (usage or rate limit) is throttling; any other refusal is a
    provider error."""
    import json as _json

    from tavily import TavilyClient
    from tavily import errors as tavily_errors

    key = (key if key is not None else os.environ.get(TAVILY_KEY, "")).strip()
    if not key:
        raise RuntimeError(f"{TAVILY_KEY} is not set in the host environment (the keyless mode is not used)")
    client = TavilyClient(api_key=key)

    def search(query: str, count: int) -> SearchReply:
        try:
            reply = client.search(query, search_depth="basic", max_results=count, include_answer=False,
                                  include_raw_content=False, include_images=False, include_usage=True,
                                  timeout=int(timeout))  # fmt: skip
        except tavily_errors.UsageLimitExceededError as error:
            raise Throttled(f"HTTP 429: {error}") from None
        except (tavily_errors.ForbiddenError, tavily_errors.InvalidAPIKeyError, tavily_errors.BadRequestError) as error:
            raise ProviderError(f"{type(error).__name__}: {error}") from None
        results = [{"title": str(r.get("title") or ""), "url": str(r.get("url") or ""),
                    "snippet": str(r.get("content") or "")} for r in reply.get("results", [])]  # fmt: skip
        credits = (reply.get("usage") or {}).get("credits")
        page = _json.dumps(reply).encode()
        if key in page.decode():
            raise ProviderError("the reply contains the key")  # never recorded
        return SearchReply(
            200, [r for r in results if r["url"]][:count], page, int(credits) if credits is not None else None
        )

    search.provider = f"Tavily (tavily-python {_version('tavily-python')}, basic)"  # type: ignore[attr-defined]
    return search


def _version(package: str) -> str:
    from importlib.metadata import version

    return version(package)


def _ddgs_version() -> str:
    from importlib.metadata import version

    return version("ddgs")


@dataclass
class Pacer:
    """Paces searches across the whole run (one shared instance): at least ``interval`` seconds apart, and after a
    throttled reply a pause that doubles (``first_pause`` up to ``max_pause``) until a search succeeds. A search that
    would wait longer than ``max_wait`` is not sent."""

    interval: float = 5.0
    first_pause: float = 60.0
    max_pause: float = 600.0
    max_wait: float = 300.0
    next_allowed: float = 0.0
    pause: float = 0.0
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep

    def wait(self) -> float | None:
        """Wait for the next slot; the seconds waited, or None if the wait would exceed ``max_wait``."""
        wait = self.next_allowed - self.clock()
        if wait > self.max_wait:
            return None
        if wait > 0:
            self.sleep(wait)
        return max(wait, 0.0)

    def done(self, throttled: bool) -> None:
        if throttled:
            self.pause = min(max(self.first_pause, self.pause * 2), self.max_pause)
            self.next_allowed = self.clock() + self.pause
        else:
            self.pause = 0.0
            self.next_allowed = self.clock() + self.interval


PACER = Pacer()


SEARCH_SPEC = ToolSpec(
    name="web_search",
    description=(
        "Search the public web (DuckDuckGo) and return up to `count` results (default 5, at most 10), each with "
        "its title, URL and a snippet. Results are external web content, not from /documents. A session may make at "
        f"most {MAX_SEARCHES} searches."
    ),
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The search query."},
            "count": {"type": "integer", "description": "How many results to return (1-10; default 5)."},
        },
        "required": ["query"],
    },
)
READ_SPEC = ToolSpec(
    name="web_read",
    description=(
        "Read the text of a web page (HTML or plain text) whose URL appeared in this session's web_search results "
        f"or as a link on a page read with web_read. Returns at most {PAGE_BYTES} bytes of the page's text from "
        "character `offset` (default 0), with the text's full length. The text is external web content, not from "
        f"/documents. A session may make at most {MAX_READS} reads."
    ),
    parameters={
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "The page's URL."},
            "offset": {"type": "integer", "description": "The character to start from (default 0)."},
        },
        "required": ["url"],
    },
)


def _now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


@dataclass
class WebBroker:
    """Serves ``web_search`` and ``web_read`` for one session, with its budgets, provenance chain and records."""

    searcher: Searcher | None
    transport: Transport = http_transport
    resolver: Callable[[str, int], list[str]] = resolve
    allowed: Callable[[str], bool] = address_allowed
    max_searches: int = MAX_SEARCHES
    max_reads: int = MAX_READS
    records: list[WebCall] = field(default_factory=list)
    discovered: set[str] = field(default_factory=set)  # normalised URLs that may be read
    pages: dict[str, dict[str, Any]] = field(default_factory=dict)  # normalised URL -> fetched page (title, text)
    robots: dict[str, urllib.robotparser.RobotFileParser | None] = field(default_factory=dict)
    last_request: dict[str, float] = field(default_factory=dict)
    pacer: Pacer = field(default_factory=lambda: PACER)  # shared across sessions

    @classmethod
    def default(cls) -> WebBroker:
        """The run's broker: Tavily (basic), paced by the shared ``PACER``. DuckDuckGo (``duckduckgo_searcher``) is
        kept for the record: it refused automated queries from this machine (HTTP 202), 2026-12-23."""
        return cls(tavily_searcher())

    @property
    def credits(self) -> int:
        """Search credits used in this session, as the provider reported them (1 assumed when a reply gave none)."""
        return sum(r.details.get("credits") or 1 for r in self.records
                   if r.tool == "web_search" and r.outcome == "ok")  # fmt: skip

    def tools(self) -> list[WebTool]:
        return [WebTool(self, SEARCH_SPEC), WebTool(self, READ_SPEC)]

    def _call(self, tool: str, arguments: dict[str, Any], response: int | None) -> WebCall:
        call = WebCall(len(self.records) + 1, _now(), response, tool, dict(arguments))
        self.records.append(call)
        return call

    # web_search

    def search(self, arguments: dict[str, Any], response: int | None = None) -> WebCall:
        started = time.monotonic()
        call = self._call("web_search", arguments, response)
        try:
            if sum(1 for r in self.records if r.tool == "web_search") > self.max_searches:
                call.outcome = "budget_exhausted"
                raise Refused(f"the session's {self.max_searches} web searches are used up")
            query = arguments.get("query")
            if not isinstance(query, str) or not query.strip():
                raise Refused("web_search needs a 'query': the search query")
            if len(query) > QUERY_CHARS:
                raise Refused(f"the query is longer than {QUERY_CHARS} characters")
            count = arguments.get("count", DEFAULT_RESULTS)
            count = DEFAULT_RESULTS if not isinstance(count, int) else min(max(count, 1), MAX_RESULTS)
            if self.searcher is None:
                raise Refused("web search is not configured")
            provider = str(getattr(self.searcher, "provider", "the search provider"))
            url = getattr(self.searcher, "url", None)
            chain: list[dict[str, Any]] = []
            call.details = {"provider": provider, "count": count, "chain": chain}
            if url and not self._allowed_by_robots(url, chain, time.monotonic() + TIMEOUT):
                raise Refused("the search provider's robots.txt does not allow searching")
            waited = self.pacer.wait()
            call.details["paced_seconds"] = None if waited is None else round(waited, 1)
            if waited is None:
                call.outcome = "throttled"
                raise Refused("the search provider is limiting requests; the search was not sent (try again later)")
            try:
                reply = self.searcher(query, count)
            except Throttled as throttled:
                self.pacer.done(throttled=True)
                call.outcome, call.details["provider_reply"] = "throttled", str(throttled)
                raise Refused("the search provider is limiting requests; no results (try again later)") from None
            self.pacer.done(throttled=False)
            call.body = reply.page
            results = []
            for item in reply.results[:count]:
                link = str(item.get("url", ""))
                results.append({"title": _strip(str(item.get("title", "")))[:TITLE_CHARS], "url": link,
                                "snippet": _strip(str(item.get("snippet", "")))[:SNIPPET_CHARS]})  # fmt: skip
                if link:
                    self.discovered.add(normalise(link))
            call.details |= {"status": reply.status, "credits": reply.credits, "page_bytes": len(reply.page),
                             "page_sha256": hashlib.sha256(reply.page).hexdigest(), "results": results}  # fmt: skip
            lines = [f"[EXTERNAL WEB CONTENT: search results from the public web ({provider.split(' (')[0]}), not "
                     f"from /documents. Query: {query!r}; retrieved {call.at}; {len(results)} results.]"]  # fmt: skip
            for n, result in enumerate(results, 1):
                lines += [f"{n}. {result['title']}", f"   {result['url']}", f"   {result['snippet']}"]
            call.shown = "\n".join(lines) if results else lines[0] + "\nNo results."
        except Refused as refusal:
            call.outcome = call.outcome if call.outcome != "ok" else "refused"
            call.message = str(refusal)
            call.shown = f"error: {refusal}"
        except Exception as error:  # the provider or the network
            self.pacer.done(throttled=False)
            call.outcome, call.message = "error", f"{type(error).__name__}: {error}"
            call.shown = f"error: the search failed ({type(error).__name__}: {str(error)[:200]})"
        call.seconds = round(time.monotonic() - started, 2)
        return call

    # web_read

    def read(self, arguments: dict[str, Any], response: int | None = None) -> WebCall:
        started = time.monotonic()
        call = self._call("web_read", arguments, response)
        try:
            if sum(1 for r in self.records if r.tool == "web_read") > self.max_reads:
                call.outcome = "budget_exhausted"
                raise Refused(f"the session's {self.max_reads} web reads are used up")
            url = arguments.get("url")
            if not isinstance(url, str) or not url.strip():
                raise Refused("web_read needs a 'url'")
            offset = arguments.get("offset", 0)
            if not isinstance(offset, int) or offset < 0:
                raise Refused("offset must be a whole number, 0 or more")
            check_url(url)
            key = normalise(url)
            if key not in self.discovered:
                raise Refused("only URLs found in this session's search results, or as links on pages read in this "
                              "session, can be read")  # fmt: skip
            page = self.pages.get(key)
            cached = page is not None
            if page is None:
                page = self._fetch(url, call)
                self.pages[key] = page
            text = page["text"]
            chunk, end = page_slice(text, offset)
            call.details |= {"cached": cached, "offset": offset, "end": end, "text_chars": len(text)}
            header = (f"[EXTERNAL WEB CONTENT: not from /documents. Retrieved by the harness from the public web. "
                      f"Source: {page['final_url']} (requested {url}), retrieved {page['retrieved']}; title: "
                      f"{page['title']!r}; characters {offset}-{end} of {len(text)}.]")  # fmt: skip
            call.shown = f"{header}\n{chunk}"
        except Refused as refusal:
            call.outcome = call.outcome if call.outcome != "ok" else "refused"
            call.message = str(refusal)
            call.shown = f"error: {refusal}"
        except Exception as error:  # the network or the page
            call.outcome, call.message = "error", f"{type(error).__name__}: {error}"
            call.shown = f"error: the page could not be read ({type(error).__name__}: {str(error)[:200]})"
        call.seconds = round(time.monotonic() - started, 2)
        return call

    def _get(self, url: str, chain: list[dict[str, Any]], deadline: float) -> Response:
        """One checked GET, recorded in ``chain``."""
        parts = check_url(url)
        host = parts.hostname or ""
        port = parts.port or (443 if parts.scheme == "https" else 80)
        addresses = self.resolver(host, port)
        if not addresses:
            raise Refused(f"{host} could not be resolved")
        refused = [a for a in addresses if not self.allowed(a)]
        if refused:
            chain.append({"url": url, "addresses": addresses, "refused": refused})
            raise Refused(f"{host} resolves to an address that is not on the public internet")
        wait = self.last_request.get(host, 0.0) + HOST_INTERVAL - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self.last_request[host] = time.monotonic()
        left = deadline - time.monotonic()
        if left <= 0:
            raise Refused(f"no reply within {TIMEOUT:.0f} seconds")
        target = urllib.parse.urlunsplit(("", "", parts.path or "/", parts.query, ""))
        result = self.transport(parts.scheme, host, port, addresses[0], target, left)
        chain.append({"url": url, "address": addresses[0], "status": result.status,
                      "headers": {k: v for k, v in result.headers.items() if k in KEPT_HEADERS},
                      "bytes": len(result.body), "truncated": result.truncated})  # fmt: skip
        return result

    def _allowed_by_robots(self, url: str, chain: list[dict[str, Any]], deadline: float) -> bool:
        parts = urllib.parse.urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self.robots:
            parser: urllib.robotparser.RobotFileParser | None = urllib.robotparser.RobotFileParser()
            try:
                result = self._get(f"{origin}/robots.txt", chain, deadline)
                if result.status in (401, 403):
                    parser.disallow_all = True  # type: ignore[union-attr]
                elif 200 <= result.status < 300:
                    body = decode_body(result.body, result.headers.get("content-encoding"))
                    parser.parse(body.decode("utf-8", errors="replace").splitlines())  # type: ignore[union-attr]
                elif result.status >= 500:
                    parser.disallow_all = True  # type: ignore[union-attr]
                else:
                    parser = None  # no robots.txt: everything is allowed
            except Refused:
                raise
            except Exception:
                parser = None
            self.robots[origin] = parser
        robots = self.robots[origin]
        return robots is None or robots.can_fetch(USER_AGENT, url)

    def _fetch(self, url: str, call: WebCall) -> dict[str, Any]:
        deadline = time.monotonic() + TIMEOUT
        chain: list[dict[str, Any]] = []
        call.details["chain"] = chain
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            if not self._allowed_by_robots(current, chain, deadline):
                raise Refused(f"the site's robots.txt does not allow reading {current}")
            result = self._get(current, chain, deadline)
            if result.status in (301, 302, 303, 307, 308):
                location = result.headers.get("location")
                if not location:
                    raise Refused(f"a redirect ({result.status}) without a location")
                current = urllib.parse.urljoin(current, location)
                continue
            break
        else:
            raise Refused(f"more than {MAX_REDIRECTS} redirects")
        if result.status != 200:
            raise Refused(f"the server answered {result.status}")
        mime, _, parameters = result.headers.get("content-type", "").partition(";")
        mime = mime.strip().lower()
        if mime not in CONTENT_TYPES:
            raise Refused(f"only HTML and plain-text pages can be read, not {mime or 'an unknown type'}")
        body = decode_body(result.body, result.headers.get("content-encoding"))
        charset = None
        for parameter in parameters.split(";"):
            name, _, value = parameter.strip().partition("=")
            if name.lower() == "charset":
                charset = value.strip().strip('"') or None
        try:
            title, text, links = extract(body, mime, charset)
        except LookupError:  # an unknown charset
            title, text, links = extract(body, mime, "utf-8")
        for link in links:
            absolute = urllib.parse.urljoin(current, link)
            if urllib.parse.urlsplit(absolute).scheme in ("http", "https"):
                self.discovered.add(normalise(absolute))
        call.body = result.body
        call.details |= {
            "final_url": current,
            "content_type": mime,
            "charset": charset,
            "body_bytes": len(result.body),
            "body_sha256": hashlib.sha256(result.body).hexdigest(),
            "body_truncated": result.truncated,
            "title": title,
            "text": text,
            "links": len(links),
        }
        return {"final_url": current, "title": title, "text": text, "retrieved": call.at}


def _strip(text: str) -> str:
    """Search snippets carry <strong> highlighting; keep the words only."""
    parser = _Extractor()
    parser.feed(text)
    parser.close()
    return " ".join("".join(parser.parts).split())


@dataclass
class WebTool:
    """One of the broker's tools, in the shape the investigator's loop runs (``spec`` and ``run``)."""

    broker: WebBroker
    spec: ToolSpec

    def run(self, call: ToolCall, response: int) -> Command:
        method = self.broker.search if self.spec.name == "web_search" else self.broker.read
        record = method(dict(call.arguments), response)
        return Command(call.id, call.arguments, record.shown, seconds=record.seconds, tool=self.spec.name,
                       status=record.outcome)  # fmt: skip


def records_of(broker: WebBroker) -> Iterable[dict[str, Any]]:
    return (r.as_record() for r in broker.records)
