# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ChangeRequest:
    """A proposed change: a pull request on GitHub and Forgejo, a merge request on GitLab.

    `head_sha` is part of its identity, not decoration. A verdict binds to the commit it
    judged, never to the change request's moving head, and a record without the SHA could
    not say which commit it is about.
    """

    number: int
    head_ref: str
    head_sha: str
    base_ref: str
    title: str = ""
    body: str = ""
    state: str = ""
    cross_repository: bool = False
