# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class Peer:
    """A bidirectional, line-delimited JSON-RPC 2.0 peer on asyncio streams (stdlib only).

    The peer never touches stdout itself: every outbound line goes through the injected
    `write_line`, and every diagnostic goes to stderr, so a caller that owns stdout for a protocol
    (ACP) cannot be corrupted by the peer.
    """

    _UNSERIALISABLE = "Internal error: unserialisable result"
