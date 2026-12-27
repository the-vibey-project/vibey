# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The per-forge dialects of the managed workflow set (vibey-gh ADR-0006, #1578).

There is one template tree. What differs between forges is declared here: where the files go,
what a placeholder renders to, and which templates have been ported. A template is moved into
`FORGEJO_PORTED` only once nothing in it needs GitHub; until then it is waived with a reason,
which `vibey-gh check` and `vibey-gh install` print. The ADR's "verification owed" list still
applies: no rendering here has been run on a live Forgejo runner.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar

from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.workflow_dialect import WorkflowDialect
from vibey.infrastructure.gh.services.interfaces.workflow_dialects_interface import (
    WorkflowDialectsInterface,
)


class WorkflowDialects(WorkflowDialectsInterface):
    GH_CLI: ClassVar[str] = "still calls the gh CLI"
    CLAUDE_ACTION: ClassVar[str] = "uses anthropics/claude-code-action and the gh CLI"
    WORKFLOW_RUN: ClassVar[str] = "needs a workflow_run trigger, unverified on Forgejo"
    FORGE_TOKEN: ClassVar[str] = "runs a forge call whose token is not yet filled for Forgejo"

    FORGEJO_PORTED: ClassVar[frozenset[str]] = frozenset({"provenance.yml", "skip-markers.yml"})

    FORGEJO_WAIVED: ClassVar[dict[str, str]] = {
        "automation-bootstrap.yml": GH_CLI,
        "branch-health.yml": WORKFLOW_RUN,
        "branch-intake.yml": GH_CLI,
        "branch-sync.yml": GH_CLI,
        "changelog.yml": FORGE_TOKEN,
        "codeql.yml": "uses github/codeql-action, which reports to GitHub code scanning",
        "conventional-commits.yml": GH_CLI,
        "conversation.yml": CLAUDE_ACTION,
        "documentation.yml": CLAUDE_ACTION,
        "github-release.yml": GH_CLI,
        "issue-automation.yml": CLAUDE_ACTION,
        "merge-train.yml": WORKFLOW_RUN,
        "pr-evaluate.yml": WORKFLOW_RUN,
        "pr-review.yml": CLAUDE_ACTION,
        "promote-to-main.yml": WORKFLOW_RUN,
        "release-repair.yml": CLAUDE_ACTION,
        "release-surfaces.yml": "publishes through the GitHub Pages actions",
        "repository-profile.yml": GH_CLI,
        "ruleset-drift.yml": FORGE_TOKEN,
    }

    GITHUB: ClassVar[WorkflowDialect] = WorkflowDialect(
        forge=ForgeKind.GITHUB.value,
        directory=".github/workflows",
        server_url="https://github.com",
        dependabot=True,
    )

    FORGEJO: ClassVar[WorkflowDialect] = WorkflowDialect(
        forge=ForgeKind.FORGEJO.value,
        directory=".forgejo/workflows",
        server_url="${{ github.server_url }}",
        dependabot=False,
        ported=FORGEJO_PORTED,
        waived=FORGEJO_WAIVED,
    )

    def select(self, cfg: GhConfig) -> WorkflowDialect:
        """Forgejo only when `.vibey-gh.toml` declares it. An undeclared repository keeps the
        GitHub files it has, as every command that predates `[platform]` does; GitLab and
        Bitbucket have no dialect yet, so they keep them too."""
        declared = cfg.platform.declared and cfg.platform.kind == self.FORGEJO.forge
        return self.FORGEJO if declared else self.GITHUB

    def others(self, dialect: WorkflowDialect) -> Sequence[WorkflowDialect]:
        return tuple(d for d in (self.GITHUB, self.FORGEJO) if d.directory != dialect.directory)

    def installs(self, dialect: WorkflowDialect, template: str) -> bool:
        return dialect.ported is None or template in dialect.ported

    def waiver(self, dialect: WorkflowDialect, template: str) -> str:
        return (dialect.waived or {}).get(template, "has not been ported yet")
