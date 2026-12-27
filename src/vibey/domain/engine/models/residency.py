# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from typing import Final


class Residency:
    """Pure residency policy implementation for seat slugs and model selection.

    This module implements the logic described in ADR‑0046.
    """

    RESERVED_SEATS: Final[frozenset[str]] = frozenset({"probe", "dead"})

    UNROUTABLE_NO_MODEL: Final = "no local model can carry this job"

    CHOSEN_RESIDENT: Final = "resident"

    CHOSEN_DEFAULT: Final = "default"

    CHOSEN_FIRST_DECLARED: Final = "first declared"

    _OUTSIDE_SLUG: Final = re.compile(r"[^a-z0-9-]")
