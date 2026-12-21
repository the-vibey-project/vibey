# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ExecOpts` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ExecOptsInterface(Protocol):
    @staticmethod
    def build_exec_argv(opts: ExecOptsInterface) -> list[str]:
        """Build ``codex exec … -- <prompt>``."""
        ...

    @staticmethod
    def build_resume_argv(thread_id: str | None, opts: ExecOptsInterface) -> list[str]:
        """Build ``codex exec resume <id|--last> … -- <prompt>``."""
        ...

    @staticmethod
    def build_probe_argv(opts: ExecOptsInterface) -> list[str]:
        """Build the capacity-probe argv (ephemeral, read-only, fixed prompt)."""
        ...
