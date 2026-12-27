# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re


class AnnounceRecords:
    """The frozen records `vibey-gh announce` speaks in, apart from the code that makes them.

    They live here, and not in `vibey.infrastructure.gh.services.announce`, so the announce seams can name them without
    reaching what the announcer imports: the transport, `flatten`, the version reader. An
    interface declares; it never consumes, and import-linter's `vibey_gh interfaces declare
    seams` contract holds that edge by edge. This module imports the standard library only.
    """

    PLAIN_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

    HEX_SHA = re.compile(r"^[0-9a-f]{7,40}$")

    KNOWN = "known"

    UNKNOWN = "unknown"

    REANCHORED = "reanchored"

    _REFNAME_FORBIDDEN = re.compile(r"[\x00-\x20\x7f~^:?*\[\\]|\.\.|@\{|//")
