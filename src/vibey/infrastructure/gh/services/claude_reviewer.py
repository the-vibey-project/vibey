# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

from vibey.infrastructure.gh.services.approver_run import ApproverRun
from vibey.infrastructure.gh.services.interfaces.claude_reviewer_interface import (
    ClaudeReviewerInterface,
)
from vibey.infrastructure.gh.services.interfaces.reviewer_launcher_interface import (
    ReviewerLauncherInterface,
)


class ClaudeReviewer(ClaudeReviewerInterface, ReviewerLauncherInterface):
    """Implements `ReviewerLauncherInterface` with the Claude Code CLI as the approver agent."""

    def __init__(
        self,
        *,
        root: Path,
        env: Mapping[str, str],
        command: str = ApproverRun.DEFAULT_COMMAND,
        timeout: int = ApproverRun.DEFAULT_TIMEOUT,
        run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    ) -> None:
        self._root = root
        self._env = dict(env)
        self._command = command
        self._timeout = timeout
        self._run = run

    @staticmethod
    def prompt(number: int, head: str, marker: str) -> str:
        return (
            f"Review pull request #{number}, pinned to head {head}. Follow your agent "
            "definition exactly: run the approval check first, always as "
            f"`python -m vibey.infrastructure.gh.approval_check {number} --head {head}` (the only form you "
            "are permitted), and obey its exit code, refuse "
            "if you wrote any of the diff, review only then, and approve only through "
            f"`python -m vibey.infrastructure.gh.approval_check {number} --head {head} --approve --body ...` "
            "with a verdict block that names what you checked and what you could not. The "
            f"approval body MUST begin with the line `{marker}`."
        )

    def argv(self, number: int, head: str, marker: str = "approver-run:-") -> list[str]:
        return [
            self._command,
            "-p",
            self.prompt(number, head, marker),
            # Anything not on the allowlist is refused, not asked about; no MCP server but
            # none is loaded at all.
            "--permission-mode",
            "dontAsk",
            "--strict-mcp-config",
            "--agent",
            "unattended-approver",
            "--allowedTools",
            ",".join(
                (
                    *ApproverRun.ALLOWED_TOOLS,
                    *(f.format(number=number) for f in ApproverRun.CHECK_FORMS),
                )
            ),
            "--disallowedTools",
            ",".join(ApproverRun.DENIED_TOOLS),
        ]

    def launch(self, number: int, head: str, marker: str) -> tuple[int, str]:
        try:
            done = self._run(
                self.argv(number, head, marker),
                cwd=self._root,
                env=self._env,
                capture_output=True,
                text=True,
                timeout=self._timeout,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return 1, f"the reviewer could not run: {exc}"
        return done.returncode, (done.stdout or "") + (done.stderr or "")
