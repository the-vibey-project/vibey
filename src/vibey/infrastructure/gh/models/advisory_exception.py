# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class AdvisoryException:
    """One declared exception: a reviewed decision to accept one advisory, for one package,
    in one npm workspace, until a date.

    `reason` is the reachability evidence that justifies it; `retire_when` the condition
    that ends it early (a patched release, an upstream change); `upstream` links to where
    that condition is tracked.

    `fix_unreachable` lets the exception stand although a patched release exists, because no
    package that depends on this one accepts it: it names who pins the vulnerable range and
    what that range is. The gate verifies one thing itself, that the package is dev-only in the
    workspace's lockfile, and refuses the field for a package that ships.
    """

    advisory: str
    package: str
    workspace: str
    reason: str
    added: date
    expires: date
    retire_when: str
    upstream: tuple[str, ...] = ()
    fix_unreachable: str | None = None
