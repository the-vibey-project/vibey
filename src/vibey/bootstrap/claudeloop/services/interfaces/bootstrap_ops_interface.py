# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BootstrapOps` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.claudeloop.services.interfaces.enqueue_result_interface import (
        EnqueueResultInterface,
    )
    from vibey.domain.claudeloop.services.interfaces.snapshot_ref_interface import (
        SnapshotRefInterface,
    )
    from vibey.infrastructure.claudeloop.repositories.interfaces.run_resource_store_interface import (
        RunResourceStoreInterface,
    )


@runtime_checkable
class BootstrapOpsInterface(Protocol):
    @staticmethod
    def enqueue_wind_down(
        cwd: Path, run_id: str | None = ..., *, reason: str = ...
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_stop(cwd: Path, run_id: str | None = ...) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_prompt(
        cwd: Path, text: str, *, immediate: bool, run_id: str | None = ...
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_model(
        cwd: Path, model: str, *, run_id: str | None = ...
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_effort(
        cwd: Path, effort: str, *, run_id: str | None = ...
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_preset(
        cwd: Path, preset: str, *, run_id: str | None = ...
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_permission_mode(
        cwd: Path, mode: str, *, run_id: str | None = ...
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_cwd(
        cwd: Path, path: str, *, run_id: str | None = ...
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_slash(
        cwd: Path, text: str, *, run_id: str | None = ...
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_tool_decision(
        cwd: Path, request_id: str, *, allow: bool, reason: str = ..., run_id: str | None = ...
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_resource(
        cwd: Path,
        *,
        action: str,
        kind: str,
        value: str,
        name: str | None = ...,
        run_id: str | None = ...,
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_response_feedback(
        cwd: Path, verdict: str, *, note: str = ..., run_id: str | None = ...
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def enqueue_response_retry(
        cwd: Path, *, run_id: str | None = ...
    ) -> EnqueueResultInterface: ...

    @staticmethod
    def get_resource_store(cwd: Path, run_id: str | None = ...) -> RunResourceStoreInterface: ...

    @staticmethod
    def memory_list(cwd: Path, run_id: str | None = ...) -> list[dict[str, str]]: ...

    @staticmethod
    def memory_get(cwd: Path, name: str, run_id: str | None = ...) -> str: ...

    @staticmethod
    def memory_set(cwd: Path, name: str, body: str, run_id: str | None = ...) -> Path: ...

    @staticmethod
    def memory_rm(cwd: Path, name: str, run_id: str | None = ...) -> None: ...

    @staticmethod
    def artifact_list(cwd: Path, run_id: str | None = ...) -> list[str]: ...

    @staticmethod
    def artifact_get(cwd: Path, name: str, run_id: str | None = ...) -> Path: ...

    @staticmethod
    def artifact_put(cwd: Path, name: str, source: Path, run_id: str | None = ...) -> Path: ...

    @staticmethod
    def artifact_rm(cwd: Path, name: str, run_id: str | None = ...) -> None: ...

    @staticmethod
    def chat_list(cwd: Path) -> list[dict[str, Any]]: ...

    @staticmethod
    def chat_show(cwd: Path, session_id: str) -> dict[str, Any]: ...

    @staticmethod
    def chat_rename(cwd: Path, session_id: str, alias: str) -> dict[str, Any]: ...

    @staticmethod
    def chat_delete(cwd: Path, session_id: str) -> bool: ...

    @staticmethod
    def chat_pin(cwd: Path, session_id: str) -> dict[str, Any]: ...

    @staticmethod
    def chat_unpin(cwd: Path, session_id: str) -> dict[str, Any]: ...

    @staticmethod
    def chat_unread(cwd: Path, session_id: str) -> dict[str, Any]: ...

    @staticmethod
    def chat_read(cwd: Path, session_id: str) -> dict[str, Any]: ...

    @staticmethod
    def chat_share(cwd: Path, session_id: str) -> dict[str, str]: ...

    @staticmethod
    def chat_project(cwd: Path, session_id: str, project: str) -> dict[str, Any]: ...

    @staticmethod
    def last_response_text(cwd: Path, run_id: str | None = ...) -> str: ...

    @staticmethod
    def copy_response(cwd: Path, run_id: str | None = ...) -> str: ...

    @staticmethod
    def research_status(cwd: Path, run_id: str | None = ...) -> list[dict[str, Any]]: ...

    @staticmethod
    def list_runs(cwd: Path) -> list[dict[str, Any]]: ...

    @staticmethod
    def run_status(cwd: Path, run_id: str | None = ...) -> dict[str, Any]: ...

    @staticmethod
    def emit_snapshot(
        cwd: Path,
        *,
        run_id: str | None = ...,
        bundle: bool = ...,
        out: Path | None = ...,
        builder_factory: Callable[..., Any] = ...,
    ) -> SnapshotRefInterface:
        """Write a manual handoff snapshot for a run; optionally copy JSON to ``out``."""
        ...

    @staticmethod
    def watch_bus(
        cwd: Path,
        *,
        run_id: str | None = ...,
        follow: bool = ...,
        poll_seconds: float = ...,
        sleep: Callable[[float], None] = ...,
    ) -> None:
        """Print bus.jsonl (state publications) to stdout; optionally follow."""
        ...

    @staticmethod
    def list_savepoints(cwd: Path, run_id: str | None = ...) -> list[dict[str, Any]]: ...

    @staticmethod
    def unwind_savepoint(
        cwd: Path, to: str, *, backup: bool = ..., run_id: str | None = ...
    ) -> dict[str, Any]: ...

    @staticmethod
    def reset_project_state(cwd: Path, *, yes: bool) -> dict[str, Any]:
        """Delete the entire project `.claudeloop/` tree."""
        ...

    @staticmethod
    def tail_events(
        cwd: Path,
        *,
        run_id: str | None = ...,
        follow: bool = ...,
        since_bytes: int = ...,
        poll_seconds: float = ...,
        chatter_only: bool = ...,
        sleep: Callable[[float], None] = ...,
    ) -> None: ...
