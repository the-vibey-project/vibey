# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Noise` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class NoiseInterface(Protocol):
    @staticmethod
    def register_noisy_logger(name: str) -> None:
        """Append a logger name to the default registry for the lifetime of the process."""
        ...

    @staticmethod
    def silence_noisy_loggers(*names: str, level: int = ..., include_defaults: bool = ...) -> None:
        """Clamp the named loggers to ``level``."""
        ...
