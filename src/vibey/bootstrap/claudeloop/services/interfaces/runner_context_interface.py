# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunnerContext` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.claudeloop.services.interfaces.doctor_environment_interface import (
        DoctorEnvironmentInterface,
    )
    from vibey.application.runners.services.interfaces.stream_ui_interface import StreamUiInterface
    from vibey.domain.claudeloop.models.log_plan import LogPlan
    from vibey.domain.claudeloop.services.interfaces.work_plan_interface import WorkPlanInterface
    from vibey.infrastructure.claudeloop.services.interfaces.backend_environment_resolver_interface import (
        BackendEnvironmentResolverInterface,
    )
    from vibey.infrastructure.claudeloop.services.interfaces.runner_config_interface import (
        RunnerConfigInterface,
    )
    from vibey.infrastructure.claudeloop.services.interfaces.sdk_session_catalog_interface import (
        SdkSessionCatalogInterface,
    )


@runtime_checkable
class RunnerContextInterface(Protocol):
    @staticmethod
    def build_runner(
        *,
        cwd: Path,
        config: RunnerConfigInterface,
        session_id: str | None = ...,
        resume: str | None = ...,
        continue_conversation: bool = ...,
        log_file: Path | None = ...,
        plan: WorkPlanInterface | None = ...,
        plan_path: Path | None = ...,
        stream_ui: StreamUiInterface | None = ...,
        attach: list[Path] | None = ...,
        add_folders: list[Path] | None = ...,
        skills: list[str] | None = ...,
        plugins: list[str] | None = ...,
        connectors: dict[str, Any] | None = ...,
        from_github: str | None = ...,
        import_issue: str | None = ...,
        slash: str | None = ...,
        run_id: str | None = ...,
        append_system_prompt: str | None = ...,
        wind_down_at: datetime | None = ...,
        capabilities: Path | None = ...,
        allow_api_key: bool = ...,
    ) -> RunnerContextInterface: ...

    @staticmethod
    def build_session_catalog() -> SdkSessionCatalogInterface: ...

    @staticmethod
    def build_doctor_environment() -> DoctorEnvironmentInterface: ...

    @staticmethod
    def build_backend_resolver(
        *, allow_api_key: bool = ...
    ) -> BackendEnvironmentResolverInterface: ...

    @staticmethod
    def check_resume_backend(*, cwd: Path, session_id: str, config: RunnerConfigInterface) -> None:
        """Refuse to resume a session against a backend other than the one it last ran on. Raises BackendProfileError (a ValueError) naming both."""
        ...

    @staticmethod
    def build_api_click_group() -> Any: ...

    @staticmethod
    def configure_cli_logging(*, plan: LogPlan, log_file: Path | None = ...) -> None:
        """Apply the resolved -v / -q / --log-level plan to this process."""
        ...
