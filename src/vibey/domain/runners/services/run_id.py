# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The run id every runner validates: exactly one safe path segment (ADR-0046 §10).

A run id becomes one directory name under a runner's `runs/`. The pattern admits letters,
digits, dot, underscore and hyphen, and refuses a leading dot, so `../..` or `.hidden` can
never be built from caller input. Shared here so no runner keeps a copy of its own (10.e).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from vibey.domain.runners.services.interfaces.run_id_interface import RunIdInterface


@dataclass(frozen=True, slots=True)
class RunId(RunIdInterface):
    """A validated run identifier that is safe as a single path segment.

    Declared by ``interfaces/run_id_interface.py::RunIdInterface``.
    """

    _RUN_ID_PATTERN = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")

    value: str

    @classmethod
    def parse(cls, raw: str) -> RunId:
        """Return a validated run id, or raise ValueError naming what is wrong."""
        candidate = raw.strip()
        if not RunId._RUN_ID_PATTERN.match(candidate):
            raise ValueError(
                f"invalid run id {raw!r}: must be 1-128 characters of letters, "
                "digits, '.', '_' or '-', and start with a letter or digit"
            )
        return cls(candidate)
