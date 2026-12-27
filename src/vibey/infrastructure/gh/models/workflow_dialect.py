# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""How one forge takes the managed workflows: data only (vibey-gh ADR-0006)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WorkflowDialect:
    """What `render_workflow` and `installed` need to know about one forge.

    `ported` names the templates that may be installed there, or `None` for every template
    (the forge they were written for). `waived` gives the reason for each one that is not.
    A template in neither is not installed either: nothing reaches a forge unclassified.
    `token_env` is the variable the forge client reads its token from, empty when the
    repository has not named one.
    """

    forge: str
    directory: str
    server_url: str
    dependabot: bool
    token_env: str
    ported: frozenset[str] | None = None
    waived: Mapping[str, str] | None = None
