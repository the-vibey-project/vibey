# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ClientHomes` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class ClientHomesInterface(Protocol):
    @classmethod
    def from_environ(
        cls,
        environ: Mapping[str, str],
        *,
        home_dir: str,
        platform: str,
        is_dir: Callable[[str], bool],
    ) -> ClientHomesInterface:
        """The homes `environ` names (absolute ones only, trailing slashes dropped). `is_dir` is the caller's look at the file system, asked only on Linux for Zed's two folders."""
        ...

    def codex(self, home_dir: str) -> str:
        """Codex's own folder: `CODEX_HOME`, else `~/.codex`."""
        ...

    def claude(self, home_dir: str) -> str:
        """Claude Code's own folder: `CLAUDE_CONFIG_DIR`, else `~/.claude`."""
        ...
