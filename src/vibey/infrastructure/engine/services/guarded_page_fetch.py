# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import codecs
import contextlib
import http.client
import ipaddress
import socket
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any

from vibey.application.engine.contracts.web_page import WebPage
from vibey.domain.engine.models.web_target import WebTarget
from vibey.domain.engine.models.web_tool_failed import WebToolFailed
from vibey.domain.engine.models.web_tool_refused import WebToolRefused
from vibey.domain.engine.models.web_tool_settings import WebToolSettings
from vibey.domain.engine.services.interfaces.web_tool_policy_interface import WebToolPolicyInterface
from vibey.domain.engine.services.web_tools import WebTools
from vibey.infrastructure.engine.models._cancelled import _Cancelled
from vibey.infrastructure.engine.models.guarded_fetch import GuardedFetch
from vibey.infrastructure.engine.services._live import _Live
from vibey.infrastructure.engine.services.fetch import Fetch
from vibey.infrastructure.engine.services.interfaces.guarded_page_fetch_interface import (
    GuardedPageFetchInterface,
)
from vibey.infrastructure.engine.services.untrusted_text import UntrustedText

type Resolve = Callable[[str, int], Sequence[str]]
type Connect = Callable[[str, str, int, str, float], Any]


class GuardedPageFetch(GuardedPageFetchInterface):
    """Declared by `interfaces/guarded_fetch_interface.py::GuardedPageFetchInterface`."""

    def __init__(
        self,
        *,
        policy: WebToolPolicyInterface = WebTools.web_tool_policy(),
        resolve: Resolve | None = None,
        connect: Connect = Fetch.pinned_connect,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._policy = policy
        self._resolve = resolve if resolve is not None else self.system_addresses
        self._connect = connect
        self._clock = clock

    @staticmethod
    def system_addresses(host: str, port: int) -> list[str]:
        """Every address the system resolves `host` to; none when the lookup fails."""
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError:
            return []
        return [str(info[4][0]) for info in infos]

    async def fetch(
        self, target: WebTarget, settings: WebToolSettings, reached: list[str] | None = None
    ) -> WebPage:
        loop = asyncio.get_running_loop()
        done: asyncio.Future[WebPage] = loop.create_future()
        timeout = settings.timeout_seconds
        live = _Live(self._clock() + timeout, self._clock, reached)

        def settle(result: WebPage | None, error: BaseException | None) -> None:
            if done.done():
                return  # the deadline passed first: nobody is waiting for this any more
            if error is not None:
                done.set_exception(error)
            else:
                done.set_result(result)  # type: ignore[arg-type]

        def run() -> None:
            try:
                page = self._fetch(target, settings, live)
            except _Cancelled:
                outcome: tuple[WebPage | None, BaseException | None] = (
                    None,
                    WebToolFailed(self._late(timeout), hosts=tuple(live.hosts)),
                )
            except (WebToolRefused, WebToolFailed) as exc:
                outcome = (None, exc)
            except BaseException as exc:  # noqa: BLE001 - named by its class, with the hosts
                outcome = (
                    None,
                    WebToolFailed(
                        f"the page could not be fetched ({type(exc).__name__})",
                        hosts=tuple(live.hosts),
                    ),
                )
            else:
                outcome = (page, None)
            try:
                loop.call_soon_threadsafe(settle, *outcome)
            except RuntimeError:
                return  # the loop has closed: the caller went away long ago

        threading.Thread(target=run, name="vibey-web-fetch", daemon=True).start()
        try:
            return await asyncio.wait_for(done, timeout=timeout)
        except TimeoutError:
            live.cancel()
            raise WebToolFailed(self._late(timeout), hosts=tuple(live.hosts)) from None
        except asyncio.CancelledError:
            live.cancel()  # the request went away (the hub stopping): send nothing more
            raise

    @staticmethod
    def _late(timeout: float) -> str:
        return f"the page did not finish answering within {timeout:g}s"

    def _fetch(self, target: WebTarget, settings: WebToolSettings, live: _Live) -> WebPage:
        current = target
        for _ in range(settings.max_redirects + 1):
            live.hosts.append(current.host)
            hosts = tuple(live.hosts)
            address = self._address(current, hosts, live)
            left = live.check()
            connection = live.adopt(
                self._connect(current.scheme, current.host, current.port, address, left)
            )
            try:
                # Connect now, not lazily inside `request`: a cancel that lands while the
                # connection is being made is then seen before one byte is sent.
                opened = getattr(connection, "connect", None)
                if opened is not None:
                    opened()
                live.bound(connection)
                connection.request("GET", current.target, headers=dict(GuardedFetch.HEADERS))
                live.bound(connection)
                response = connection.getresponse()
                location = response.getheader("Location")
                if response.status in GuardedFetch._REDIRECTS and location:
                    current = self._follow(current, location, settings, hosts)
                    continue
                return self._page(current, response, settings, hosts, live, connection)
            except (OSError, http.client.HTTPException) as exc:
                live.check()  # a socket shut by the caller's cancel is the deadline, not a fault
                raise WebToolFailed(
                    f"the page could not be fetched ({type(exc).__name__})", hosts=hosts
                ) from None
            finally:
                connection.close()
        raise WebToolFailed(
            f"stopped after {settings.max_redirects} redirects", hosts=tuple(live.hosts)
        )

    @staticmethod
    def decoded(raw: bytes, header: str) -> str:
        """`raw` as text in the page's declared charset when that is one of `TEXT_CODECS`, else
        UTF-8; an undecodable byte is a replacement character. Never raises: the page's server
        chooses the charset, and a codec that is not text (`idna`, `punycode`, `undefined`,
        `rot13`) must never decide whether the fetch is recorded."""
        found = GuardedFetch._CHARSET.search(header)
        try:
            name = codecs.lookup(found.group(1)).name if found else "utf-8"
        except LookupError:
            name = "utf-8"
        if name not in GuardedFetch.TEXT_CODECS:
            name = "utf-8"
        try:
            return raw.decode(name, "replace")
        except (LookupError, UnicodeError, ValueError):
            return raw.decode("utf-8", "replace")

    def _follow(
        self, current: WebTarget, location: str, settings: WebToolSettings, hosts: tuple[str, ...]
    ) -> WebTarget:
        try:
            return self._policy.follow(current, location, settings)
        except WebToolRefused as refused:
            raise WebToolRefused(str(refused), hosts=hosts) from None

    def _address(self, target: WebTarget, hosts: tuple[str, ...], live: _Live) -> str:
        """The checked address to connect to: the literal itself, or the first of the name's
        addresses once every one of them is public. A name is resolved within the time left, on
        its own daemon thread, so a resolver that hangs never holds the fetch past its deadline,
        and its late answer is never used."""
        try:
            addresses: Sequence[str] = [str(ipaddress.ip_address(target.host))]
        except ValueError:
            addresses = self._resolved(target, live)
        if not addresses:
            raise WebToolFailed("the page's host could not be resolved", hosts=hosts)
        for address in addresses:
            problem = self._policy.address_problem(address)
            if problem is not None:
                raise WebToolRefused(f"refused: {problem}", hosts=hosts)
        return addresses[0]

    def _resolved(self, target: WebTarget, live: _Live) -> list[str]:
        left = live.check()
        answer: list[list[str]] = []

        def resolve() -> None:
            # Any failure of the resolver is no address: the caller says the host did not resolve.
            with contextlib.suppress(Exception):
                answer.append(list(self._resolve(target.host, target.port)))

        worker = threading.Thread(target=resolve, name="vibey-web-resolve", daemon=True)
        worker.start()
        worker.join(left)
        live.check()  # the deadline, or the caller's cancel, came first: its answer is not used
        return answer[0] if answer else []

    @staticmethod
    def _page(
        target: WebTarget,
        response: Any,
        settings: WebToolSettings,
        hosts: tuple[str, ...],
        live: _Live,
        connection: Any,
    ) -> WebPage:
        if response.status != 200:
            raise WebToolFailed(f"the page answered HTTP {response.status}", hosts=hosts)
        encoding = (response.getheader("Content-Encoding") or "").strip().lower()
        if encoding not in {"", "identity"}:
            raise WebToolRefused(
                "refused: the page came compressed; vibey asks for, and reads, only uncompressed "
                "pages",
                hosts=hosts,
            )
        header = response.getheader("Content-Type") or ""
        kind = header.split(";")[0].strip().lower()
        if kind not in settings.content_types:
            # The server chose this text: shown only when short and plainly a type, never more.
            shown = (
                kind
                if GuardedFetch._TYPE.match(kind) and len(kind) <= GuardedFetch._SHOWN_TYPE_CHARS
                else "an unreadable type"
                if kind
                else ""
            )
            raise WebToolRefused(
                f"refused: not a page vibey reads ({shown or 'no content type'}): PDF, images "
                "and other binary types are refused, never extracted",
                hosts=hosts,
            )
        raw = bytearray()
        read = getattr(response, "read1", None) or response.read
        while len(raw) <= settings.max_bytes:
            # One receive at a time, each bounded by what is left of the one deadline: a page
            # that trickles a byte just inside every timeout still stops when the time is up.
            live.bound(connection)
            chunk = read(min(GuardedFetch._CHUNK, settings.max_bytes + 1 - len(raw)))
            if not chunk:
                break
            raw += chunk
        clipped = len(raw) > settings.max_bytes
        body = GuardedPageFetch.decoded(bytes(raw[: settings.max_bytes]), header)
        title, text = Fetch.html_to_text(body) if kind in GuardedFetch._HTML else ("", body.strip())
        title, text = UntrustedText.clean(title), UntrustedText.clean(text)
        return WebPage(
            url=target.url,
            hosts=hosts,
            title=title[: min(settings.max_chars, GuardedFetch.TITLE_CHARS)],
            text=text[: settings.max_chars],
            truncated=clipped or len(text) > settings.max_chars,
            content_type=kind,
        )
