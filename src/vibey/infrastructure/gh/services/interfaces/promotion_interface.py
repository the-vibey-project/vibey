# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam for what a promotion pull request says about itself (vibey ADR-0016).

`vibey-gh promote` derives the version and the file count again on every run, but the
pull request that carries them is opened once and reused for as long as it stays open.
What a reviewer reads when deciding to approve a release is therefore only as current as
the last run that WROTE it. A reuse path that never wrote anything back left one pull
request advertising `0.8.0` and five files while it proposed a 178-file `1.0.0` (#235):
the derivation was right and nobody could see it.

So the words are a contract of their own: how they are rendered, how the version the
pull request was opened at is read back out of them, and how an open pull request is
brought up to date.

The promotion it speaks for is declared here too, as `PromotionInterface`, rather than
imported from `vibey.infrastructure.gh.services.promote`: that module reaches `vibey.infrastructure.gh.services.action` through
`versioning`, and a seam that imported it — even for typing — would consume the very
module the declare-only contract keeps out of this package.
"""

from __future__ import annotations

from typing import Protocol


class PromotionInterface(Protocol):
    """What a promotion's outcome (`vibey.infrastructure.gh.services.promotion.Promotion`) offers its pull request."""

    changed_files: int
    version: str
    reason: str
    released: str | None
    previous: str | None

    def say(self, note: str) -> None:
        """Record one line of what the promotion did."""
        ...
