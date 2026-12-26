# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What the automation reads from GitHub itself, as the `gh api` calls that already ran.

A repository's settings and rulesets exist in this shape on GitHub only, and an action's
commits and the advisory database are GitHub's own data whatever forge hosts the adopter,
so these are part of the GitHub adapter and take no `[platform]`.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import (
    GhTransportInterface,
)
from vibey.infrastructure.gh.services.interfaces.git_hub_reads_interface import (
    GitHubReadsInterface,
)


@dataclass(frozen=True)
class GitHubReads(GitHubReadsInterface):
    """Implements `GitHubReadsInterface`."""

    transport: GhTransportInterface = field(default_factory=GhTransport, repr=False)

    @property
    def executable(self) -> str:
        return self.transport.executable

    def own_repository(self) -> str:
        name, problem = GitHubForge(root=".", transport=self.transport).repository_name()
        if problem:
            raise RuntimeError(problem)
        return name

    def repository(self, name: str) -> subprocess.CompletedProcess[str]:
        return self.transport.run(["api", f"repos/{name}"])

    def topics(self, name: str) -> subprocess.CompletedProcess[str]:
        return self.transport.run(["api", f"repos/{name}/topics"])

    def setting(self, name: str, endpoint: str) -> subprocess.CompletedProcess[str]:
        return self.transport.run(["api", f"repos/{name}/{endpoint}"])

    def rulesets(self, path: str) -> subprocess.CompletedProcess[str]:
        return self.transport.run(["api", "--paginate", path])

    def ruleset(self, name: str, ruleset_id: object) -> Any:
        return self.transport.json(["api", f"repos/{name}/rulesets/{ruleset_id}"])

    def commit(self, name: str, ref: str) -> Any:
        return self.transport.json(["api", f"repos/{name}/commits/{quote(ref, safe='/')}"])

    def advisory(self, advisory: str) -> Any:
        return self.transport.json(["api", f"/advisories/{advisory}"])
