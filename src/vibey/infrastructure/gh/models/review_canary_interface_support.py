# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class ReviewCanaryInterfaceSupport:
    """The seam for measuring the sovereign review against planted defects (vibey ADR-0016).

    `vibey.infrastructure.gh.services.review_canary` supplies every class declared here. The records below are the
    nouns the canary passes between them -- a case, the diff built from it, what one review of
    it scored -- and are declared beside the ports, as `BranchHealthVerdict` is, so a reader of
    a ledger entry or a test double needs nothing from the implementation.
    """

    DEFECT = "defect"

    CONTROL = "control"

    CAUGHT = "caught"

    MISSED = "missed"

    CLEAN = "clean"

    FALSE_POSITIVE = "false_positive"

    NO_VERDICT = "no_verdict"

    OUTCOMES = (CAUGHT, MISSED, CLEAN, FALSE_POSITIVE, NO_VERDICT)
