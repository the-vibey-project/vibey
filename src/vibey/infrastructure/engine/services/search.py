# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import html
import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any, Final

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.searxng_provision import SearxngProvision
from vibey.infrastructure.engine.models.deadline_exceeded import DeadlineExceeded
from vibey.infrastructure.engine.models.search_hit import SearchHit
from vibey.infrastructure.engine.models.web_search_error import WebSearchError
from vibey.infrastructure.engine.services.bounded_request import BoundedRequest
from vibey.infrastructure.engine.services.interfaces.search_interface import SearchInterface
from vibey.infrastructure.engine.services.untrusted_text import UntrustedText


class Search(SearchInterface):
    """Search backends: a local SearXNG first, always, and the Brave Search API only as a backup.

    Operator ruling (2026-11-21): all search vibey controls asks a **local** SearXNG. Its address is
    `VIBEY_SEARXNG_URL`, else `DEFAULT_SEARXNG_URL` (loopback). Brave answers a query only when that
    SearXNG failed and a key is configured (`local_first.LocalFirstSearch` applies the rule), and is
    never the primary: `VIBEY_SEARCH_PROVIDER=brave` is refused. Search is therefore always
    configured; whether the local SearXNG actually answers is what `vibey doctor` reports.

    Both are configured by the person's own environment alone, never by a file the model could read
    or a repository could commit (`VIBEY_SEARXNG_URL`; `VIBEY_BRAVE_API_KEY`, or
    `BRAVE_SEARCH_API_KEY`, the name Brave's own tools read; vibey's own name wins when both are
    set). A project's `vibey.toml` cannot point search anywhere. The one file search reads is the
    person's own record of the SearXNG vibey installed for them (`provision.json` in their
    configuration folder, ADR-0102): when their environment names neither `VIBEY_SEARXNG_URL` nor
    `VIBEY_SEARXNG_INSTANCE`, its loopback port and identity marker are used, so `vibey search` in any
    terminal finds that SearXNG and believes only it. A backend that fails raises
    `WebSearchError`, which names the backend and the cause, never the query, a URL's credentials
    or query string, or the key.

    The Brave key stays in vibey's own processes. A session never receives it: not under
    `VIBEY_BRAVE_API_KEY` (no `VIBEY_*` name reaches one), and not under the alias, which the rule
    under every child's allow-list names (`process/child_environment.py`). Its value is never in a
    `repr`, a log line, an error or `vibey doctor`; what is said is which variable configured it.

    What comes back is untrusted text from the open web. It is returned as data (title, URL,
    snippet), read at most `_RESPONSE_LIMIT` bytes within the configured timeout, and every surface
    that shows it says so.
    """

    SESSION_PREFIX: Final = "WEBSEARCH_"

    SEARCH_PROVIDER_ENV: Final = "VIBEY_SEARCH_PROVIDER"

    SEARXNG_URL_ENV: Final = "VIBEY_SEARXNG_URL"

    BRAVE_KEY_ENV: Final = "VIBEY_BRAVE_API_KEY"

    BRAVE_KEY_ALIAS_ENV: Final = "BRAVE_SEARCH_API_KEY"

    """The name Brave's own tools read the key from; `VIBEY_BRAVE_API_KEY` wins when both are set."""

    BRAVE_KEY_NAMES: Final = (BRAVE_KEY_ENV, "WEBSEARCH_BRAVE_API_KEY", BRAVE_KEY_ALIAS_ENV)

    """Every name the Brave key is read under, in order: vibey's own, the `WEBSEARCH_*` form every
`VIBEY_*` search setting has, and Brave's. None of them can reach a child process
(`process/child_environment.py`)."""

    SEARCH_TIMEOUT_ENV: Final = "VIBEY_SEARCH_TIMEOUT"

    SEARCH_RESULTS_ENV: Final = "VIBEY_SEARCH_RESULTS"

    SEARXNG_INSTANCE_ENV: Final = "VIBEY_SEARXNG_INSTANCE"

    """The `instance_name` vibey's own SearXNG answers on `/config`. Optional; when set, a SearXNG
that names itself anything else is not believed. The person's own environment sets it (Task 9d
writes it beside the SearXNG it installs); a project's `vibey.toml` never can."""

    SEARCH_IDENTITY_TTL_ENV: Final = "VIBEY_SEARCH_IDENTITY_TTL"

    DEFAULT_SEARXNG_PORT: Final = 28180

    """vibey's own SearXNG port: uncommon on purpose (not 8080 or 8888, where other software listens
by default), and below every common ephemeral range, so an outgoing connection never holds it."""

    DEFAULT_SEARXNG_URL: Final = f"http://127.0.0.1:{DEFAULT_SEARXNG_PORT}"

    """Where the local SearXNG is asked when `VIBEY_SEARXNG_URL` is unset: loopback only. Set
`VIBEY_SEARXNG_URL` to run it anywhere else."""

    SEARCH_CATEGORY: Final = "general"

    """The SearXNG category a plain query is asked in. Only engines in it are counted when deciding
whether an empty answer means every engine asked has failed: an enabled image or news engine is
never asked by a plain query, so its health says nothing about this one."""

    DEFAULT_IDENTITY_TTL_SECONDS: Final = 60.0

    """How long a SearXNG that proved it is one is believed before `/config` is asked again."""

    DEFAULT_TIMEOUT_SECONDS: Final = 15.0

    DEFAULT_RESULTS: Final = 5

    MAX_RESULTS: Final = 20

    _BRAVE_ENDPOINT: Final = "https://api.search.brave.com/res/v1/web/search"

    _TAG = re.compile(r"<[^>]+>")

    _RESPONSE_LIMIT: Final = 2_000_000

    IMPOSTOR: Final = "something other than SearXNG is listening there"

    STRANGER: Final = "a SearXNG other than the expected one is listening there"

    _UNREACHABLE: Final = (OSError, ValueError, http.client.HTTPException)

    """A request that did not complete: refused, timed out, reset, or a malformed status line."""

    _UNPARSABLE: Final = (ValueError, RecursionError)

    """JSON that cannot be read: malformed, or nested deeper than the parser will go."""

    @staticmethod
    def _alias(name: str) -> str:
        """The `WEBSEARCH_*` name of a `VIBEY_*` setting: `VIBEY_SEARCH_TIMEOUT` is
        `WEBSEARCH_TIMEOUT`, `VIBEY_SEARXNG_URL` is `WEBSEARCH_SEARXNG_URL`."""
        return Search.SESSION_PREFIX + name.removeprefix("VIBEY_").removeprefix("SEARCH_")

    @staticmethod
    def _setting(environ: Mapping[str, str], name: str) -> str:
        """`name`'s value, else its `WEBSEARCH_*` alias, stripped; empty when neither is set."""
        return (environ.get(name) or environ.get(Search._alias(name)) or "").strip()

    @staticmethod
    def _provisioned(read: Callable[[], SearxngProvision | None]) -> SearxngProvision | None:
        """The person's record of the SearXNG vibey installed, or None when there is none, or none
        that can be believed (a link, not JSON, a value vibey would not have written)."""
        try:
            return read()
        except (OSError, ValueError):
            return None

    @staticmethod
    def _setting_name(environ: Mapping[str, str], name: str) -> str | None:
        """Which of `name` and its alias `_setting` read, or None when neither is set."""
        for candidate in (name, Search._alias(name)):
            if (environ.get(candidate) or "").strip():
                return candidate
        return None

    @staticmethod
    def _check_http_url(value: str, name: str) -> None:
        """Refuse a SearXNG URL vibey cannot use as given. The value is never echoed: it may carry
        credentials. Credentials are refused outright, so none can reach a session's environment."""
        try:
            parts = urllib.parse.urlsplit(value)
            port = parts.port
        except ValueError:
            raise ConfigError(
                name, "must have a port from 1 to 65535 (the value is not shown)"
            ) from None
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            raise ConfigError(name, "must be an http(s) URL with a host (the value is not shown)")
        if port == 0:
            raise ConfigError(name, "must have a port from 1 to 65535 (the value is not shown)")
        if "@" in parts.netloc:
            raise ConfigError(
                name, "must not carry a user name or password (the value is not shown)"
            )
        if parts.query or parts.fragment or value.rstrip().endswith(("?", "#")):
            raise ConfigError(name, "must not carry a query or a fragment (the value is not shown)")
        if not UntrustedText.is_clean_url(value):
            raise ConfigError(name, "must not contain spaces or control characters")

    @staticmethod
    def display_url(url: str) -> str:
        """`url` as it may be shown: scheme, host, port and path, never its credentials, query or
        fragment. Never raises: an unreadable port is left out."""
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname or ""
        if ":" in host:
            host = f"[{host}]"
        try:
            port = f":{parts.port}" if parts.port is not None else ""
        except ValueError:
            port = ""
        return f"{parts.scheme}://{host}{port}{UntrustedText.clean(parts.path)}"

    @staticmethod
    def _positive_float(environ: Mapping[str, str], name: str, default: float) -> float:
        raw = Search._setting(environ, name)
        if not raw:
            return default
        try:
            value = float(raw)
        except ValueError as exc:
            raise ConfigError(name, f"must be a number of seconds, got {raw!r}") from exc
        if value <= 0 or value != value or value == float("inf"):
            raise ConfigError(name, f"must be a finite number above zero, got {raw!r}")
        return value

    @staticmethod
    def _bounded_int(environ: Mapping[str, str], name: str, default: int) -> int:
        raw = Search._setting(environ, name)
        if not raw:
            return default
        try:
            value = int(raw)
        except ValueError as exc:
            raise ConfigError(name, f"must be a whole number, got {raw!r}") from exc
        if not 1 <= value <= Search.MAX_RESULTS:
            raise ConfigError(name, f"must be between 1 and {Search.MAX_RESULTS}, got {value}")
        return value

    @staticmethod
    def _plain(text: object) -> str:
        """A result's title or snippet as plain, printable text: no tags, entities decoded, and no
        terminal control (`UntrustedText`), in the terminal and in `--json` alike."""
        return UntrustedText.clean(html.unescape(Search._TAG.sub("", str(text or "")))).strip()

    @staticmethod
    def _hit(title: object, url: object, snippet: object) -> SearchHit | None:
        """One result, or None when its URL is not a clean http(s) address."""
        address = str(url or "").strip()
        if not UntrustedText.is_clean_url(address):
            return None
        if urllib.parse.urlsplit(address).scheme not in {"http", "https"}:
            return None
        # A title is one line: a newline in it could forge extra lines of text output.
        heading = " ".join(Search._plain(title).split())
        return SearchHit(title=heading or address, url=address, snippet=Search._plain(snippet))

    @staticmethod
    def _unreachable(exc: BaseException) -> str:
        """Why a request did not complete, by exception type alone: an error's own text can carry
        the URL, and so the query."""
        cause = exc.reason if isinstance(exc, urllib.error.URLError) else None
        kind = type(cause if isinstance(cause, BaseException) else exc).__name__
        return f"could not be reached ({kind})"

    @staticmethod
    def _failure(backend: str, reason: str) -> WebSearchError:
        """The error a backend raises: its name, then the reason."""
        return WebSearchError(f"{backend} {reason}", reason=reason)

    @staticmethod
    def _late(timeout: float) -> str:
        """The reason for an answer that did not finish within the total deadline."""
        return f"did not finish answering within {timeout:g}s"

    @staticmethod
    def _get_json(
        opener: Callable[..., Any], request: urllib.request.Request, timeout: float, backend: str
    ) -> Mapping[str, Any]:
        """A backend's JSON object, read whole within `timeout` seconds in all, or a `WebSearchError`
        naming why not."""
        try:
            raw = (
                BoundedRequest(opener)
                .fetch(request, deadline=timeout, limit=Search._RESPONSE_LIMIT)
                .body
            )
        except urllib.error.HTTPError as exc:
            raise Search._failure(backend, f"answered HTTP {exc.code}") from None
        except DeadlineExceeded:
            raise Search._failure(backend, Search._late(timeout)) from None
        except Search._UNREACHABLE as exc:
            raise Search._failure(backend, Search._unreachable(exc)) from None
        try:
            body = json.loads(raw)
        except Search._UNPARSABLE:
            raise Search._failure(backend, "did not answer with JSON") from None
        if not isinstance(body, dict):
            raise Search._failure(backend, "did not answer with a JSON object")
        return body
