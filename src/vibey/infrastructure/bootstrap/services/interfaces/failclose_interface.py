# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Failclose` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class FailcloseInterface(Protocol):
    @staticmethod
    def require_env(name: str, *, message: str | None = ...) -> str:
        """Return ``os.environ[name]`` when truthy; raise ``ConfigurationError`` otherwise."""
        ...

    @staticmethod
    def optional_env(name: str, *, default: str = ...) -> str:
        """Return ``os.environ.get(name, default).strip()``."""
        ...

    @staticmethod
    def fail_open_env(name: str) -> str | None:
        """Return the env value when truthy, else None — for "feature disabled" semantics."""
        ...
