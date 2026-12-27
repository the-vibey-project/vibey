# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ChatCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ChatCmdInterface(Protocol):
    @staticmethod
    def list_cmd() -> None: ...

    @staticmethod
    def show(session_id: str = ...) -> None: ...

    @staticmethod
    def rename(session_id: str = ..., alias: str = ...) -> None: ...

    @staticmethod
    def delete(session_id: str = ...) -> None: ...

    @staticmethod
    def pin(session_id: str = ...) -> None: ...

    @staticmethod
    def unpin(session_id: str = ...) -> None: ...

    @staticmethod
    def unread(session_id: str = ...) -> None: ...

    @staticmethod
    def read_cmd(session_id: str = ...) -> None: ...

    @staticmethod
    def share(session_id: str = ...) -> None: ...

    @staticmethod
    def project(session_id: str = ..., project_name: str = ...) -> None: ...
