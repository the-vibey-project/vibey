# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SkipMarkersConfig:
    """`[skip_markers]`: refuse a GitHub skip marker on its way into a permanent branch.

    GitHub runs no `push` or `pull_request` workflow for a commit whose message carries
    `[skip ci]` or one of its spellings (`SKIP_MARKERS`), or a `skip-checks: true` trailer.
    On the release branch that means no CI, no publish, no tag and no documentation, and
    nothing fails to say so: the 3.0.0 promotion was squashed by hand, its body quoted old
    estimate subjects carrying the marker, and every push workflow on `main` was skipped.

    `exempt_authors` names commit authors -- an exact name or e-mail -- whose own commit
    messages may carry a marker, for an automation that deliberately skips CI on its own
    bookkeeping commits. Empty by default: nothing is exempt until somebody says so. An
    exemption never covers a pull request's title or body, which become the squash commit
    a person merges, and never a pull request into the release branch, whose push is the
    publish itself.
    """

    enabled: bool = True
    exempt_authors: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        InfrastructureGhConfig._unique_nonempty("skip_markers.exempt_authors", self.exempt_authors)
