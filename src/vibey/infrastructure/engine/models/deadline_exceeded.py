# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One search request, its headers and body read in full, under a total deadline.

A socket timeout bounds each read, not the request: a listener that sends one byte just inside
it every time -- in the status line, the headers or the body -- holds a reader for as long as it
likes. So the whole request (open, headers, body up to `limit` bytes) runs on a daemon thread
and the caller waits at most the deadline. When the deadline passes, the caller gets
`DeadlineExceeded` and moves on, and its result is dropped. An opener that can abort what a
thread opened (`AbortableOpenerInterface`, as `GuardedOpener` can) is told to, so the thread's
sockets are shut down and it ends at once (SP-ACP Task 9c, P-9c-3); with any other opener the
thread is left to end when its socket does (a daemon, it never holds the process open).

Declared by `interfaces/bounded_request_interface.py` (ADR-0016).
"""

from __future__ import annotations


class DeadlineExceeded(TimeoutError):
    """The request did not finish within its total deadline."""
