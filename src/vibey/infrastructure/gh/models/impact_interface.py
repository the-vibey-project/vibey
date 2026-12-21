# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class ImpactInterface:
    """The seams for the affected-tests map and the selection built on it (vibey ADR-0016).

    `vibey_gh.impact_*` supplies every class declared here. The nouns (a changed file, the map,
    a selection, the declared policy) sit beside the ports, as `AreaDecision` does for
    `ci-areas`, so a reader of a job output or a test double needs nothing from the
    implementation.

    The rule behind all of it is FAIL SAFE, the stance of `ci-areas`: a doubt selects the FULL
    suite and never a narrower one. Nothing here skips a check; it only decides which tests a
    change can affect, and says why.
    """

    MAP_SCHEMA = 1
