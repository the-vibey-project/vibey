# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EnqueueResult` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.runners.services.interfaces.control_inbox_interface import (
        ControlInboxInterface,
    )


@runtime_checkable
class EnqueueResultInterface(Protocol):
    @staticmethod
    def request_wind_down(
        inbox: ControlInboxInterface[Any], *, reason: str = ..., run_id: str
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_stop(
        inbox: ControlInboxInterface[Any], *, run_id: str
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_prompt(
        inbox: ControlInboxInterface[Any], text: str, *, immediate: bool, run_id: str
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_set_model(
        inbox: ControlInboxInterface[Any], model: str, *, run_id: str
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_set_effort(
        inbox: ControlInboxInterface[Any], effort: str, *, run_id: str
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_set_preset(
        inbox: ControlInboxInterface[Any], preset: str, *, run_id: str
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_set_permission_mode(
        inbox: ControlInboxInterface[Any], mode: str, *, run_id: str
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_set_cwd(
        inbox: ControlInboxInterface[Any], path: str, *, run_id: str
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_slash(
        inbox: ControlInboxInterface[Any], text: str, *, run_id: str
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_tool_decision(
        inbox: ControlInboxInterface[Any],
        request_id: str,
        *,
        allow: bool,
        reason: str = ...,
        run_id: str,
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_resource_mutate(
        inbox: ControlInboxInterface[Any],
        *,
        action: str,
        kind: str,
        value: str,
        name: str | None = ...,
        run_id: str,
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_response_feedback(
        inbox: ControlInboxInterface[Any], verdict: str, *, note: str = ..., run_id: str
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def request_response_retry(
        inbox: ControlInboxInterface[Any], *, run_id: str
    ) -> EnqueueResultInterface: ...
