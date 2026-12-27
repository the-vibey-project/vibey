# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for turning a diff into changed CI areas, a tier and matrices (vibey ADR-0016).

`vibey.infrastructure.gh.services.ci_areas` supplies every class declared here. The decision is the noun the
workflow's `plan` job publishes; it is declared beside the port, as `CommitMessage` is, so
a reader of a job output or a test double needs nothing from the implementation.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AreaDecision:
    """What a change touches and whether the whole matrix must run.

    `areas` are the declared areas any changed path belongs to. `full` is True whenever there
    is ANY doubt -- an unmapped path, an always-full path, an empty diff, an event the
    declaration does not recognise -- and `reasons` names each, for a person to read.
    `owners` are the matrix-row owners (a package directory) the changed paths selected; an
    empty set means no narrowing is known and every row of the tier is selected.
    `skip` is True only for a scheduled run whose commit is the last green one's: there is
    nothing new to prove, so no area, no row and the `skip` tier (`CiAreasInterface.unchanged`).
    """

    areas: frozenset[str]
    full: bool
    reasons: tuple[str, ...]
    owners: frozenset[str] = frozenset()
    skip: bool = False
