# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `QwenloopApp` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class QwenloopAppInterface(Protocol):
    @staticmethod
    def root(ctx: Any, version: bool = ...) -> None: ...

    @staticmethod
    def run(
        plan: Path | None = ...,
        run_id: str = ...,
        cwd: Path = ...,
        preset: str = ...,
        effort: str = ...,
        backend: Any = ...,
        max_turns: int | None = ...,
        max_attempts: int = ...,
        base_url: Any = ...,
        model: Any = ...,
        storm: bool = ...,
        owner: str = ...,
        repos_root: Path = ...,
        repo: list[str] = ...,
        author: str = ...,
        desktop_notifications: bool = ...,
        capabilities: Path | None = ...,
    ) -> None: ...

    @staticmethod
    def model_list() -> None: ...

    @staticmethod
    def inspect(profile: str = ...) -> None: ...

    @staticmethod
    def verify(entry: str | None = ..., profile: str = ..., backend: str = ...) -> None: ...

    @staticmethod
    def install(profile: str = ...) -> None: ...

    @staticmethod
    def remove(profile: str, yes: bool = ...) -> None: ...

    @staticmethod
    def doctor(backend: Any = ..., base_url: Any = ..., model: Any = ...) -> None:
        """Exit 0 only when a run could start. With an endpoint configured that means it answers and serves the model; otherwise that llama-server or vllm is installed."""
        ...

    @staticmethod
    def whoami() -> None: ...

    @staticmethod
    def usage(cwd: Path = ...) -> None: ...

    @staticmethod
    def stop(run_id: str, cwd: Path = ...) -> None: ...

    @staticmethod
    def wind_down(run_id: str, cwd: Path = ...) -> None: ...

    @staticmethod
    def prompt(run_id: str, text: str, cwd: Path = ...) -> None:
        """Send the running run a follow-up; the model reads it at the start of its next turn."""
        ...

    @staticmethod
    def server_status(backend: Any = ..., base_url: Any = ..., model: Any = ...) -> None: ...

    @staticmethod
    def server_start(backend: Any = ..., base_url: Any = ..., model: Any = ...) -> None:
        """Start the managed server, or check that the configured endpoint is ready."""
        ...

    @staticmethod
    def server_turn_worker(backend: Any = ..., base_url: Any = ..., model: Any = ...) -> None:
        """Host the configured model behind the explicit RabbitMQ shared-turn mode."""
        ...

    @staticmethod
    def server_benchmark(
        samples: int = ...,
        concurrency: int = ...,
        backend: Any = ...,
        base_url: Any = ...,
        model: Any = ...,
    ) -> None:
        """Measure direct versus hybrid dispatch and persist the faster local mode."""
        ...

    @staticmethod
    def server_stop() -> None: ...

    @staticmethod
    def tool_approve(name: str) -> None: ...

    @staticmethod
    def tool_deny(name: str) -> None: ...

    @staticmethod
    def main(args: list[str] | None = None) -> None:
        """`qwenloop`: this runner on a Qwen model (ADR-0064)."""
        ...

    @staticmethod
    def gptoss_main(args: list[str] | None = None) -> None:
        """`gptossloop`: this runner on GPT-OSS, the sovereign default engine (ADR-0064)."""
        ...
