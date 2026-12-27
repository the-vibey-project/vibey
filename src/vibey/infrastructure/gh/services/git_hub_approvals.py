# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The GitHub calls behind a delegated approval: what `approve-check` and `approver run` read,
and the one review they may write (#1577).

Part of the GitHub adapter. Both commands are on the approver's trust path, so this module
imports the transport alone: whatever it imports, `[unattended_approval] forbidden_paths`
must cover.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.interfaces.forge_transport_interface import (
    ForgeTransportInterface,
)
from vibey.infrastructure.gh.services.interfaces.git_hub_approvals_interface import (
    GitHubApprovalsInterface,
)


class GitHubApprovals(GitHubApprovalsInterface):
    """Implements `GitHubApprovalsInterface`."""

    def __init__(self, transport: ForgeTransportInterface | None = None) -> None:
        self._transport: ForgeTransportInterface = transport or GhTransport()

    def variable(self, name: str, *, cwd: Path) -> tuple[Any, str]:
        return self._transport.survey(
            ["api", f"repos/{{owner}}/{{repo}}/actions/variables/{name}"], cwd=cwd
        )

    def viewer(self, *, cwd: Path) -> tuple[Any, str]:
        return self._transport.survey(["api", "user"], cwd=cwd)

    def commits(self, number: int, *, cwd: Path) -> tuple[Any, str]:
        return self._transport.survey(["pr", "view", str(number), "--json", "commits"], cwd=cwd)

    def reviews(self, number: int, *, cwd: Path) -> tuple[Any, str]:
        return self._transport.survey(["pr", "view", str(number), "--json", "reviews"], cwd=cwd)

    def open_heads(self, *, limit: int, cwd: Path) -> tuple[Any, str]:
        return self._transport.survey(
            ["pr", "list", "--state", "open", "--limit", str(limit), "--json", "number,headRefOid"],
            cwd=cwd,
        )

    def approve(self, number: int, *, head: str, body: str, cwd: Path) -> tuple[Any, str]:
        return self._transport.survey(
            [
                "api",
                "-X",
                "POST",
                f"repos/{{owner}}/{{repo}}/pulls/{number}/reviews",
                "-f",
                "event=APPROVE",
                "-f",
                f"commit_id={head}",
                "-f",
                f"body={body}",
            ],
            cwd=cwd,
        )
