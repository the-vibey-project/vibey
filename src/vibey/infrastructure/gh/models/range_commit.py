# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RangeCommit:
    """One commit of the range, as every reader that re-derives the message sees it.

    `merge` is a FIELD rather than a filter on the read, and that is the whole of the fix
    it exists for. The log was taken with `--no-merges`, which made the narrowing invisible
    downstream: a `Co-Authored-By:`, a `Closes #N`, a `BREAKING-CHANGE:` footer or an issue
    reference written in a merge commit was simply not in the list, and four methods that
    promise the WHOLE range quietly spoke for part of it. Carrying the fact instead means
    the one reader that genuinely needs non-merge commits — the fallback subject, which a
    merge has none of — asks for them by name, and nobody else silently gets that answer.

    Authorship is the other half. A merge carries none of its own, which is why `plan`
    reports the two counts separately and why `_coauthors` skips a merge's author; the
    trailers a merge commit's message DECLARES are credit like any other and are collected.
    """

    sha: str
    # `Name <email>`, which is the one shape a `Co-Authored-By:` trailer is written in.
    author: str
    body: str
    merge: bool
