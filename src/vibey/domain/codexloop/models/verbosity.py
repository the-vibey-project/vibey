# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import IntEnum


class Verbosity(IntEnum):
    """How much detail the operator asked for.

    QUIET and NORMAL differ only in level. The three DEBUG tiers differ in
    *scope*: our own logs, then third-party libraries, then full payloads --
    because "more detail" past DEBUG is not a level, it is a wider net.
    """

    QUIET = -1
    NORMAL = 0
    VERBOSE = 1
    TRACE = 2
    FIREHOSE = 3
