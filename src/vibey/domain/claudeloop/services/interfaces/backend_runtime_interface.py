# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class BackendRuntimeInterface(Protocol):
    """A resolved profile, as the agent gateway and capacity probe consume it."""

    cli_path: str | None

    pass_effort: bool

    cost_mode: str

    local: bool

    done_marker_fallback: bool

    def environment(self) -> dict[str, str]:
        """The overlay applied on top of the inherited process environment."""
        ...
