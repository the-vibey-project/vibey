# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.claudeloop.services.interfaces.doctor_environment_interface import (
    DoctorEnvironmentInterface,
)

if TYPE_CHECKING:
    from vibey.application.claudeloop.contracts.backend_status import BackendStatus
    from vibey.application.claudeloop.contracts.tool_call_status import ToolCallStatus


@runtime_checkable
class RealDoctorEnvironmentInterface(DoctorEnvironmentInterface, Protocol):
    def find_bundled_claude_cli(self) -> str | None: ...

    def probe_backend(self, base_url: str, auth_token: str) -> BackendStatus: ...

    def probe_tool_calling(self, base_url: str, auth_token: str, model: str) -> ToolCallStatus: ...
