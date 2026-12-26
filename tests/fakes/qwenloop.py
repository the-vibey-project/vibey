# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory fakes for qwenloop's application ports."""

from collections.abc import AsyncIterator, Mapping, Sequence
from pathlib import Path

from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.model_profile import ModelProfile
from vibey.domain.qwenloop.models.repo_item import RepoItem
from vibey.domain.qwenloop.models.server_info import ServerInfo


class ScriptedInferenceServer:
    """An inference server held in memory: it answers the turn at each call's index with the
    chunks scripted for it (nothing once the script is exhausted), and records what it was
    asked and every method called."""

    def __init__(
        self,
        turns: Sequence[Sequence[ChatChunk]] = (),
        *,
        info: ServerInfo | None = None,
        healthy: bool = True,
    ) -> None:
        self.turns = [list(turn) for turn in turns]
        self.info = info or ServerInfo(
            Backend.OPENAI_COMPAT, "memory", "http://127.0.0.1:0/v1", False, True
        )
        self.healthy = healthy
        self.calls: list[str] = []
        self.seen: list[list[ChatMessage]] = []

    def inspect(self, profile: ModelProfile) -> ServerInfo | None:
        del profile
        self.calls.append("inspect")
        return self.info

    async def install(self, profile: ModelProfile) -> Path:
        self.calls.append("install")
        return Path("/memory/models") / profile.name

    async def start(self, profile: ModelProfile) -> ServerInfo:
        del profile
        self.calls.append("start")
        return self.info

    async def health(self, info: ServerInfo) -> bool:
        del info
        self.calls.append("health")
        return self.healthy

    async def chat_stream(
        self, info: ServerInfo, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[ChatChunk]:
        del info
        index = len(self.seen)
        self.seen.append(list(messages))
        for chunk in self.turns[index] if index < len(self.turns) else []:
            yield chunk

    async def stop(self, info: ServerInfo) -> None:
        del info
        self.calls.append("stop")


class ScriptedGitWorktree:
    """A worktree held in memory: the changed rows and HEAD line counts it was told, and the
    paths it was asked to restore."""

    def __init__(
        self,
        rows: Sequence[tuple[str, int, int]] = (),
        head_lines: Mapping[str, int] | None = None,
    ) -> None:
        self.rows = tuple(rows)
        self.head_lines = dict(head_lines or {})
        self.restored: list[str] = []

    def changed_line_counts(self, worktree: Path) -> tuple[tuple[str, int, int], ...]:
        del worktree
        return self.rows

    def head_line_count(self, worktree: Path, path: str) -> int:
        del worktree
        return self.head_lines.get(path, 0)

    def restore(self, worktree: Path, path: str) -> None:
        del worktree
        self.restored.append(path)


class ScriptedGuttedFileGuard:
    """A guard held in memory: each call restores the next scripted paths (none once the
    script is exhausted), or raises the given error, and records the worktrees asked about."""

    def __init__(
        self, restored: Sequence[tuple[str, ...]] = (), *, error: Exception | None = None
    ) -> None:
        self.restored = list(restored)
        self.error = error
        self.asked: list[Path] = []

    def restore_gutted(self, worktree: Path) -> tuple[str, ...]:
        self.asked.append(worktree)
        if self.error is not None:
            raise self.error
        return self.restored.pop(0) if self.restored else ()


class ScriptedGithub:
    """GitHub held in memory: the repositories, issues and pull requests it was given."""

    def __init__(
        self,
        *,
        names: Sequence[str] | None = (),
        issues: Sequence[RepoItem] | None = (),
        pull_requests: Sequence[RepoItem] | None = (),
    ) -> None:
        """None for any of them is a `gh` call that failed."""
        self.names = None if names is None else list(names)
        self.issues = None if issues is None else list(issues)
        self.pull_requests = None if pull_requests is None else list(pull_requests)

    def list_repo_names(self, owner: str) -> list[str] | None:
        del owner
        return self.names

    def list_open_issues(self, owner: str, repo: str) -> list[RepoItem] | None:
        del owner, repo
        return self.issues

    def list_open_pull_requests(self, owner: str, repo: str) -> list[RepoItem] | None:
        del owner, repo
        return self.pull_requests
