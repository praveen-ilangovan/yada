"""Experiment 017's host-side web tools (``laboratory/web.py``), without the internet or a model.

    uv run pytest laboratory/tests/test_web.py

What is ours to test:
- **safe fetching:** non-public addresses refused (also after a redirect, and for IPv4-mapped IPv6); the connection
  goes to the address that was checked; schemes, ports, credentials and local names refused; redirects bounded;
- **the provenance chain:** only URLs from this session's results, or links on pages it read, can be read;
- **bounds and budgets:** result counts, snippet and title lengths, query length, 16 KB pages with offsets, body size,
  content types, 30 searches and 60 reads;
- ``robots.txt``;
- **labels:** every result is marked as external web content;
- **the provider:** DuckDuckGo through ``ddgs``'s engine, with results, empty pages, throttling and failures told
  apart; searches paced, with a doubling pause after throttling; the provider's ``robots.txt``;
- **records:** every call, with the redirect chain and the body's digest;
- **the investigator's loop** offers and runs host-side tools, and nothing else changes.

The real HTTP transport is exercised once against a local server, with the address check relaxed for that test
only.
"""

from __future__ import annotations

import gzip
import http.server
import json
import threading
from collections.abc import Iterator, Mapping, Sequence
from typing import Any, ClassVar

import pytest

from laboratory import web
from laboratory.agent import investigate
from laboratory.web import Pacer, Response, SearchReply, WebBroker, address_allowed, check_url, normalise
from yada.llm import ChatResponse, LlmModel, Message, Role, StopReason, ToolCall, ToolSpec, Usage

PUBLIC = "93.184.216.34"


class Site:
    """A fake web: pages by URL, a resolver and a transport that records what it was asked."""

    def __init__(self, pages: dict[str, Response], addresses: dict[str, list[str]] | None = None) -> None:
        self.pages = pages
        self.addresses = addresses or {}
        self.requests: list[tuple[str, str, int, str, str]] = []

    def resolve(self, host: str, port: int) -> list[str]:
        return self.addresses.get(host, [PUBLIC])

    def transport(self, scheme: str, host: str, port: int, address: str, target: str, timeout: float) -> Response:
        self.requests.append((scheme, host, port, address, target))
        url = f"{scheme}://{host}{target}"
        return self.pages.get(url, Response(404, {}, b"", False))


def html(body: str, status: int = 200, **headers: str) -> Response:
    return Response(status, {"content-type": "text/html; charset=utf-8", **headers}, body.encode(), False)


def searcher(*urls: str) -> Any:
    def search(query: str, count: int) -> SearchReply:
        results = [{"title": f"<strong>Result</strong> {n}", "url": u, "snippet": f"About <b>{query}</b> {n}"}
                   for n, u in enumerate(urls, 1)]  # fmt: skip
        return SearchReply(200, results[:count], b"<html>results page</html>")

    search.provider = "DuckDuckGo (test)"  # type: ignore[attr-defined]
    return search


def unpaced() -> Pacer:
    return Pacer(sleep=lambda seconds: None)


def broker(site: Site, *urls: str, **kwargs: Any) -> WebBroker:
    return WebBroker(searcher(*urls), transport=site.transport, resolver=site.resolve, pacer=unpaced(), **kwargs)


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.1.2.3",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "100.64.0.1",
        "0.0.0.0",
        "224.0.0.1",
        "::1",
        "fc00::1",
        "fe80::1",
        "::ffff:127.0.0.1",
        "::ffff:10.0.0.1",
    ],
)
def test_non_public_addresses_are_refused(address: str) -> None:
    assert not address_allowed(address)


@pytest.mark.parametrize("address", [PUBLIC, "2606:4700::6810:84e5", "::ffff:93.184.216.34"])
def test_public_addresses_are_allowed(address: str) -> None:
    assert address_allowed(address)


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/x",
        "file:///etc/passwd",
        "https://user:pw@example.com/",
        "https://example.com:8080/",
        "http://localhost/",
        "http://host.docker.internal/",
        "http://printer.local/",
        "https:///nohost",
    ],
)
def test_unsafe_urls_are_refused(url: str) -> None:
    with pytest.raises(web.Refused):
        check_url(url)


def test_search_results_are_bounded_labelled_and_make_their_urls_readable() -> None:
    urls = [f"https://example.com/{n}" for n in range(12)]
    b = broker(Site({}), *urls)

    call = b.search({"query": "split purchase detection", "count": 50})

    assert call.outcome == "ok" and len(call.details["results"]) == 10
    assert call.shown.startswith("[EXTERNAL WEB CONTENT: search results from the public web (DuckDuckGo), not from "
                                 "/documents. Query: 'split purchase detection'")  # fmt: skip
    assert "1. Result 1\n   https://example.com/0\n   About split purchase detection 1" in call.shown
    assert "<strong>" not in call.shown
    assert normalise(urls[9]) in b.discovered and normalise(urls[11]) not in b.discovered
    assert b.search({"query": "x" * 401}).outcome == "refused"
    assert b.search({"query": "  "}).shown == "error: web_search needs a 'query': the search query"


def test_searches_and_reads_have_budgets_and_failures_count() -> None:
    b = broker(Site({}), "https://example.com/a", max_searches=2, max_reads=1)
    b.search({"query": "q"})
    b.search({"query": ""})  # a refused call still counts
    assert b.search({"query": "q"}).outcome == "budget_exhausted"
    b.read({"url": "https://example.com/a"})
    third = b.read({"url": "https://example.com/a"})
    assert third.outcome == "budget_exhausted" and "1 web reads are used up" in third.shown


def test_only_discovered_urls_are_read_and_links_extend_the_chain() -> None:
    page = html(
        "<html><head><title>A guide</title><script>evil()</script></head><body><h1>Audit</h1>"
        '<p>Look for <a href="/b#part">split</a> payments.</p><a href="mailto:x@y.z">mail</a></body></html>'
    )
    site = Site({"https://example.com/robots.txt": Response(404, {}, b"", False), "https://example.com/a": page,
                 "https://example.com/b": html("<p>second page</p>")})  # fmt: skip
    b = broker(site, "https://example.com/a")

    assert b.read({"url": "https://example.com/a"}).outcome == "refused"  # not yet discovered
    b.search({"query": "audit"})
    first = b.read({"url": "https://example.com/a#top"})
    second = b.read({"url": "https://example.com/b"})  # a link on the first page
    composed = b.read({"url": "https://example.com/a?data=secret"})

    assert first.outcome == "ok" and "Audit\nLook for split payments." in first.shown
    assert "evil" not in first.shown and "title: 'A guide'" in first.shown
    assert first.shown.startswith("[EXTERNAL WEB CONTENT: not from /documents. Retrieved by the harness from the "
                                  "public web. Source: https://example.com/a#top")  # fmt: skip
    assert second.outcome == "ok" and "second page" in second.shown
    assert composed.outcome == "refused" and "only URLs found in this session" in composed.shown
    assert first.details["body_sha256"] and first.body == page.body and first.details["chain"][-1]["status"] == 200


def test_the_connection_goes_to_the_checked_address_and_private_ones_are_refused() -> None:
    site = Site(
        {
            "https://good.example/": html("<p>ok</p>"),
            "https://bounce.example/": html("", 302, location="https://internal.example/admin"),
        },
        {"internal.example": ["10.0.0.5"], "mixed.example": [PUBLIC, "127.0.0.1"]},
    )
    b = broker(site, "https://good.example/", "https://bounce.example/", "https://mixed.example/")
    b.search({"query": "q"})

    assert b.read({"url": "https://good.example/"}).outcome == "ok"
    assert all(request[3] == PUBLIC for request in site.requests)
    redirected = b.read({"url": "https://bounce.example/"})
    assert redirected.outcome == "refused" and "not on the public internet" in redirected.shown
    assert not any(request[1] == "internal.example" for request in site.requests)  # never connected
    assert b.read({"url": "https://mixed.example/"}).outcome == "refused"  # any non-public address refuses the host


def test_redirects_are_bounded_and_checked() -> None:
    loop = {f"https://loop.example/{n}": html("", 301, location=f"/{n + 1}") for n in range(10)}
    site = Site({**loop, "https://ftp.example/": html("", 302, location="ftp://ftp.example/file")})
    b = broker(site, "https://loop.example/0", "https://ftp.example/")
    b.search({"query": "q"})
    assert "more than 5 redirects" in b.read({"url": "https://loop.example/0"}).shown
    assert "only http and https" in b.read({"url": "https://ftp.example/"}).shown


def test_pages_are_served_16_kb_at_a_time_from_one_fetch() -> None:
    text = "é" * 20_000  # two bytes each in UTF-8
    site = Site({"https://example.com/long": Response(200, {"content-type": "text/plain; charset=utf-8"},
                                                       text.encode(), False)})  # fmt: skip
    b = broker(site, "https://example.com/long")
    b.search({"query": "q"})

    first = b.read({"url": "https://example.com/long"})
    rest = b.read({"url": "https://example.com/long", "offset": 8192})

    assert "characters 0-8192 of 20000" in first.shown and first.shown.endswith("é" * 8192)
    assert "characters 8192-16384 of 20000" in rest.shown and rest.details["cached"]
    assert len([r for r in site.requests if r[4] == "/long"]) == 1  # paging does not fetch again
    assert b.read({"url": "https://example.com/long", "offset": -1}).outcome == "refused"


def test_content_types_size_and_encoding() -> None:
    zipped = gzip.compress(b"<p>compressed words</p>")
    site = Site({
        "https://example.com/doc.pdf": Response(200, {"content-type": "application/pdf"}, b"%PDF", False),
        "https://example.com/z": Response(200, {"content-type": "text/html", "content-encoding": "gzip"}, zipped,
                                          False),
        "https://example.com/big": Response(200, {"content-type": "text/plain"}, b"x" * 100, True),
    })  # fmt: skip
    b = broker(site, "https://example.com/doc.pdf", "https://example.com/z", "https://example.com/big")
    b.search({"query": "q"})
    assert "only HTML and plain-text pages" in b.read({"url": "https://example.com/doc.pdf"}).shown
    assert "compressed words" in b.read({"url": "https://example.com/z"}).shown
    assert b.read({"url": "https://example.com/big"}).details["body_truncated"] is True


def test_robots_txt_is_respected_and_read_once_per_site() -> None:
    robots = Response(200, {"content-type": "text/plain"}, b"User-agent: *\nDisallow: /private/\n", False)
    site = Site({"https://example.com/robots.txt": robots, "https://example.com/open": html("<p>open</p>"),
                 "https://example.com/private/x": html("<p>secret</p>")})  # fmt: skip
    b = broker(site, "https://example.com/open", "https://example.com/private/x")
    b.search({"query": "q"})
    assert b.read({"url": "https://example.com/open"}).outcome == "ok"
    assert "robots.txt does not allow" in b.read({"url": "https://example.com/private/x"}).shown
    assert [r[4] for r in site.requests].count("/robots.txt") == 1


def test_provider_and_network_failures_come_back_as_text() -> None:
    def failing(query: str, count: int) -> SearchReply:
        raise OSError("connection reset")

    def unexpected(query: str, count: int) -> SearchReply:
        raise web.ProviderError("the page holds neither results nor a no-results notice")

    assert WebBroker(failing, pacer=unpaced()).search({"query": "q"}).shown == (
        "error: the search failed (OSError: connection reset)"
    )
    call = WebBroker(unexpected, pacer=unpaced()).search({"query": "q"})
    assert call.outcome == "error" and "neither results nor a no-results notice" in call.shown
    assert WebBroker(None).search({"query": "q"}).shown == "error: web search is not configured"


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(round(seconds, 1))
        self.now += seconds


def test_searches_are_paced_and_throttling_backs_off_without_hammering() -> None:
    clock = Clock()
    pacer = Pacer(clock=clock, sleep=clock.sleep)
    replies: list[Any] = ["ok", "throttled", "throttled", "ok", "ok"]
    sent: list[float] = []

    def provider(query: str, count: int) -> SearchReply:
        sent.append(clock.now)
        if replies.pop(0) == "throttled":
            raise web.Throttled("HTTP 202")
        return SearchReply(200, [{"title": "t", "url": "https://a.example/", "snippet": "s"}], b"page")

    b = WebBroker(provider, pacer=pacer)
    outcomes = [b.search({"query": f"q{n}"}) for n in range(5)]

    assert [c.outcome for c in outcomes] == ["ok", "throttled", "throttled", "ok", "ok"]
    assert outcomes[1].shown == "error: the search provider is limiting requests; no results (try again later)"
    assert outcomes[1].details["provider_reply"] == "HTTP 202"
    assert clock.slept == [5.0, 60.0, 120.0, 5.0]  # interval; pause; doubled pause; interval after success
    assert [round(s - sent[0]) for s in sent] == [0, 5, 65, 185, 190]


def test_a_search_that_would_wait_too_long_is_not_sent() -> None:
    clock = Clock()
    pacer = Pacer(clock=clock, sleep=clock.sleep, next_allowed=clock.now + 400)
    calls: list[str] = []
    b = WebBroker(lambda q, c: calls.append(q) or SearchReply(200, [], b""), pacer=pacer)  # type: ignore[func-returns-value]

    call = b.search({"query": "q"})

    assert (call.outcome, calls) == ("throttled", [])
    assert call.shown == "error: the search provider is limiting requests; the search was not sent (try again later)"


def test_the_providers_robots_txt_is_respected() -> None:
    def provider(query: str, count: int) -> SearchReply:
        return SearchReply(200, [], b"No results.")

    provider.url = "https://search.example/html/"  # type: ignore[attr-defined]
    robots = Response(200, {"content-type": "text/plain"}, b"User-agent: *\nDisallow: /html\n", False)
    site = Site({"https://search.example/robots.txt": robots})
    b = WebBroker(provider, transport=site.transport, resolver=site.resolve, pacer=unpaced())
    assert b.search({"query": "q"}).shown == "error: the search provider's robots.txt does not allow searching"


DDG_PAGE = """<html><body><div class="serp__results">
<div class="result results_links results_links_deep web-result"><div class="links_main links_deep result__body">
<h2 class="result__title"><a class="result__a"
 href="https://www.example.org/split">Detecting <b>split</b> purchases</a></h2>
<a class="result__snippet"
 href="https://www.example.org/split">Auditors look for <b>payments</b> just below thresholds.</a>
</div></div>
<div class="result results_links web-result"><div class="links_main result__body">
<h2 class="result__title"><a class="result__a" href="https://duckduckgo.com/y.js?ad=1">An advert</a></h2>
<a class="result__snippet" href="https://duckduckgo.com/y.js?ad=1">Buy now</a>
</div></div></div></body></html>"""


class FakeDDGResponse:
    def __init__(self, status: int, text: str) -> None:
        self.status_code, self.text, self.content = status, text, text.encode()


@pytest.mark.parametrize(
    ("status", "text", "expected"),
    [
        (200, DDG_PAGE, "results"),
        (200, "<html><div class='no-results'>No results.</div></html>", "empty"),
        (202, "<html>slow down</html>", "throttled"),
        (429, "", "throttled"),
        (200, "<html><div class='anomaly-modal'>Unfortunately, bots use DuckDuckGo too.</div></html>", "throttled"),
        (500, "", "error"),
        (200, "<html><body>a changed layout</body></html>", "error"),
    ],
)
def test_the_duckduckgo_searcher_tells_results_empty_throttled_and_failed_apart(
    monkeypatch: pytest.MonkeyPatch, status: int, text: str, expected: str
) -> None:
    sent: list[tuple[str, str, Any]] = []
    from ddgs.engines.duckduckgo import Duckduckgo

    def request(self: Any, method: str, url: str, **kwargs: Any) -> FakeDDGResponse:
        sent.append((method, url, kwargs.get("data")))
        return FakeDDGResponse(status, text)

    monkeypatch.setattr(type(Duckduckgo(proxy=None, timeout=5).http_client), "request", request)
    search = web.duckduckgo_searcher()
    if expected == "throttled":
        with pytest.raises(web.Throttled):
            search("split purchase", 5)
    elif expected == "error":
        with pytest.raises(web.ProviderError):
            search("split purchase", 5)
    else:
        reply = search("split purchase", 5)
        assert reply.status == 200
        if expected == "results":
            assert reply.results == [{"title": "Detecting split purchases", "url": "https://www.example.org/split",
                                      "snippet": "Auditors look for payments just below thresholds."}]  # fmt: skip
        else:
            assert reply.results == []
    assert sent[0][:2] == ("POST", "https://html.duckduckgo.com/html/") and sent[0][2]["q"] == "split purchase"
    assert search.provider.startswith("DuckDuckGo (ddgs ")  # type: ignore[attr-defined]


@pytest.fixture
def local_server() -> Iterator[int]:
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = f"<p>path {self.path} agent {self.headers['User-Agent']}</p>".encode()
            self.send_response(200 if self.path != "/robots.txt" else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: Any) -> None:
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server.server_address[1]
    server.shutdown()


def test_the_real_transport_connects_to_the_checked_address(local_server: int) -> None:
    """Port 80 is the only plain-HTTP port allowed, so the URL names port 80 and the transport is redirected."""

    def to_local(scheme: str, host: str, port: int, address: str, target: str, timeout: float) -> Response:
        assert (host, port, address) == ("site.example", 80, "127.0.0.1")
        return web.http_transport(scheme, host, local_server, address, target, timeout)

    b = WebBroker(searcher("http://site.example/page?x=1"), transport=to_local,
                  resolver=lambda host, port: ["127.0.0.1"], allowed=lambda address: True, pacer=unpaced())  # fmt: skip
    b.search({"query": "q"})
    call = b.read({"url": "http://site.example/page?x=1"})
    assert call.outcome == "ok", call.shown
    assert f"path /page?x=1 agent {web.USER_AGENT}" in call.shown


MODEL = LlmModel("scripted", "scripted-model", "r1", 262_144, frozenset())


class Scripted:
    def __init__(self, *messages: Message) -> None:
        self.messages = list(messages)
        self.tools: list[list[str]] = []

    def model(self) -> LlmModel:
        return MODEL

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        self.tools.append([t.name for t in tools])
        message = self.messages.pop(0)
        stop = StopReason.TOOL_CALLS if message.tool_calls else StopReason.END
        return ChatResponse(message, stop, Usage(10, 5), MODEL)


def test_the_loop_offers_and_runs_host_side_tools() -> None:
    site = Site({"https://example.com/robots.txt": Response(404, {}, b"", False),
                 "https://example.com/a": html("<p>method</p>")})  # fmt: skip
    b = broker(site, "https://example.com/a")
    llm = Scripted(
        Message(Role.ASSISTANT, tool_calls=(ToolCall("c1", "web_search", {"query": "audit methods"}),)),
        Message(
            Role.ASSISTANT,
            tool_calls=(ToolCall("c2", "web_read", {"url": "https://example.com/a"}), ToolCall("c3", "nonesuch", {})),
        ),
        Message(Role.ASSISTANT, "Done."),
    )

    run = investigate(llm, None, "q", max_steps=5, host_tools=b.tools())  # type: ignore[arg-type]

    assert run.outcome == "answered" and llm.tools[0] == ["bash", "web_search", "web_read"]
    search, read, unknown = run.steps[0].commands[0], *run.steps[1].commands
    assert (search.tool, read.tool, read.status) == ("web_search", "web_read", "ok") and "method" in read.result
    assert unknown.result == "error: there is no tool 'nonesuch'; the tools are bash, web_search and web_read"
    assert [r.tool for r in b.records] == ["web_search", "web_read"] and b.records[1].response == 2


class FakeTavily:
    """The SDK's client, recording what it is asked; replies or raises as told."""

    calls: ClassVar[list[dict[str, Any]]] = []
    keys: ClassVar[list[str | None]] = []
    behaviour: ClassVar[Any] = None

    def __init__(self, api_key: str | None = None, **kwargs: Any) -> None:
        FakeTavily.keys.append(api_key)

    def search(self, query: str, **kwargs: Any) -> dict[str, Any]:
        FakeTavily.calls.append({"query": query, **kwargs})
        if isinstance(FakeTavily.behaviour, Exception):
            raise FakeTavily.behaviour
        snippet = "<b>snippet</b> " * 3
        results = [{"title": f"T{n}", "url": f"https://site{n}.example/", "content": snippet, "score": 0.5}
                   for n in range(kwargs["max_results"])]  # fmt: skip
        return {"query": query, "results": [*results, {"title": "no url", "url": ""}], "usage": {"credits": 1}}


@pytest.fixture
def fake_tavily(monkeypatch: pytest.MonkeyPatch) -> type[FakeTavily]:
    import tavily

    FakeTavily.calls, FakeTavily.keys, FakeTavily.behaviour = [], [], None
    monkeypatch.setattr(tavily, "TavilyClient", FakeTavily)
    monkeypatch.setenv(web.TAVILY_KEY, "tvly-TEST-KEY-123")
    return FakeTavily


def test_tavily_searches_in_basic_mode_and_records_each_reported_credit(fake_tavily: type[FakeTavily]) -> None:
    b = WebBroker(web.tavily_searcher(), pacer=unpaced())

    calls = [b.search({"query": "split purchases", "count": 3}), b.search({"query": "q2"})]

    sent = fake_tavily.calls[0]
    assert fake_tavily.keys == ["tvly-TEST-KEY-123"]  # never keyless
    assert (sent["search_depth"], sent["max_results"], sent["include_usage"]) == ("basic", 3, True)
    assert not (sent["include_answer"] or sent["include_raw_content"] or sent["include_images"])
    assert calls[0].outcome == "ok" and len(calls[0].details["results"]) == 3  # the URL-less result is dropped
    assert calls[0].shown.startswith("[EXTERNAL WEB CONTENT: search results from the public web (Tavily), not from")
    assert "1. T0\n   https://site0.example/\n   snippet snippet snippet" in calls[0].shown
    assert [c.details["credits"] for c in calls] == [1, 1] and b.credits == 2
    assert normalise("https://site2.example/") in b.discovered
    assert "tvly-TEST-KEY-123" not in json.dumps([r.as_record() for r in b.records]) + "".join(c.shown for c in calls)


def test_tavily_limits_and_refusals_come_back_as_results(fake_tavily: type[FakeTavily]) -> None:
    from tavily import errors

    clock = Clock()
    pacer = Pacer(clock=clock, sleep=clock.sleep)
    b = WebBroker(web.tavily_searcher(), pacer=pacer)
    fake_tavily.behaviour = errors.UsageLimitExceededError("limit")
    limited = b.search({"query": "q"})
    fake_tavily.behaviour = errors.InvalidAPIKeyError("bad key")
    refused = b.search({"query": "q"})

    assert limited.outcome == "throttled" and limited.details["provider_reply"].startswith("HTTP 429")
    assert refused.outcome == "error" and "InvalidAPIKeyError" in refused.shown
    assert clock.slept == [60.0]  # the pause after the 429
    assert b.credits == 0  # failed searches report no credits


def test_tavily_needs_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(web.TAVILY_KEY, raising=False)
    with pytest.raises(RuntimeError, match="TAVILY_API_KEY is not set"):
        web.tavily_searcher()
