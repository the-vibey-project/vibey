# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface


@runtime_checkable
class StandardLibraryLoggerInterface(LoggerInterface, Protocol):
    def bind(self, **kwargs: object) -> LoggerInterface: ...

    def debug(self, event: str, **kwargs: object) -> None: ...

    def info(self, event: str, **kwargs: object) -> None: ...

    def warning(self, event: str, **kwargs: object) -> None: ...

    def error(self, event: str, **kwargs: object) -> None: ...
