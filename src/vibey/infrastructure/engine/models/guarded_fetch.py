# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import Any, Final

from vibey.infrastructure.engine.services.fetch import Fetch

type Resolve = Callable[[str, int], Sequence[str]]
type Connect = Callable[[str, str, int, str, float], Any]


class GuardedFetch:
    """The hub's guarded fetch of one page a principal named (ADR-0102, SP-ACP Task 9b).

    The domain policy (`domain/web_tools.py`) has already read the URL as a public http(s) target
    inside the person's `[web]` host lists. This adapter does what needs a network, and nothing more:

    - **Every address checked, and the one checked is the one connected to.** A name is resolved
      once per hop and every address it answers must be public (`address_problem`); the connection
      is pinned to the first of them (`fetch.pinned_connect`), so a DNS answer that changes between
      the check and the connection (rebinding) cannot steer it inward. Nothing is cached between
      hops: a name asked again is checked again.
    - **Every redirect is a new target**, read and checked by the policy (no step from https down to
      http, no host the person denies), at most `[web] max_redirects` of them.
    - **Fixed headers, and only these:** a fixed User-Agent, an Accept, and `Accept-Encoding:
      identity`. No cookie is kept or sent, no credential, no header the caller chose.
    - **Nothing is ever decompressed.** An answer with any `Content-Encoding` but identity is
      refused before one byte of its body is read, so no compressed bomb can expand here.
    - **Only the person's content types** (`[web] content_types`; PDF, images and other binary
      types are refused, never extracted), at most `max_bytes` read and `max_chars` returned, as
      plain text cleaned of terminal control (`UntrustedText`).
    - **One deadline in all** (`[web] timeout_seconds`), fail closed: the fetch runs on its own
      daemon thread and the caller waits at most that long. Every step inside -- the resolution (on
      its own bounded thread), each connection, the request, the response and every receive, across
      every redirect -- is given only the time left of that one deadline, never a fresh timeout. When
      the caller gives up, the fetch is marked cancelled under a lock and its live socket shut: from
      then on nothing is resolved, connected, sent or read, a connection made after the cancel is
      closed the moment it is handed over, and the thread ends.

    Errors name the cause by exception type, never the URL; each carries the hosts reached, for the
    record. Declared by `interfaces/guarded_fetch_interface.py`; the port it fills is the application's
    `WebFetchPortInterface`.
    """

    HEADERS: Final[dict[str, str]] = {
        "User-Agent": Fetch.USER_AGENT,
        "Accept": "text/html,text/plain;q=0.9,*/*;q=0.1",
        "Accept-Encoding": "identity",
    }

    """Every header a fetch sends; the caller adds none."""

    _REDIRECTS: Final = frozenset({301, 302, 303, 307, 308})

    _HTML: Final = frozenset({"text/html", "application/xhtml+xml"})

    _TYPE: Final = re.compile(r"^[a-z0-9][a-z0-9!#$&^_.+-]*/[a-z0-9][a-z0-9!#$&^_.+-]*$")

    _CHARSET: Final = re.compile(r"charset=([\w-]+)")

    _SHOWN_TYPE_CHARS: Final = 64

    """The longest server-chosen content type a refusal repeats (it reaches the ledger)."""

    TITLE_CHARS: Final = 300

    """The longest page title kept (and never more than `[web] max_chars`)."""

    TEXT_CODECS: Final = frozenset(
        {
            "utf-8",
            "ascii",
            "latin-1",
            *(f"iso8859-{n}" for n in (*range(1, 12), *range(13, 17))),
            *(f"cp{n}" for n in range(1250, 1259)),
            "utf-16",
            "utf-32",
            "gbk",
            "gb18030",
            "big5",
            "shift_jis",
            "euc_jp",
            "euc_kr",
            "koi8-r",
            "koi8-u",
        }
    )

    """The text codecs a page may name, as `codecs.lookup(...).name` spells them; any other falls
back to UTF-8."""

    _CHUNK: Final = 64 * 1024

    """The most bytes one receive asks for."""
