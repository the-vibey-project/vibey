# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class SliceLayer(StrEnum):
    """The four CDD scopes (ADR-0039)."""

    PROJECT = "project"
    PHASE = "phase"
    EPIC = "epic"
    STORY = "story"
