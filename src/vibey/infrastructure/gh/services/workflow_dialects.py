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
from dataclasses import replace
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
    NO_TOKEN_ENV: ClassVar[str] = "needs [platform] token_env to name the forge token's variable"

    FORGEJO_PORTED: ClassVar[frozenset[str]] = frozenset(
        {"changelog.yml", "provenance.yml", "skip-markers.yml"}
    )

    # Ported templates that call the forge, so they install only with a named token variable.
    FORGEJO_NEEDS_TOKEN: ClassVar[frozenset[str]] = frozenset({"changelog.yml"})

    FORGEJO_WAIVED: ClassVar[dict[str, str]] = {
        "automation-bootstrap.yml": GH_CLI,
        "branch-health.yml": WORKFLOW_RUN,
        "branch-intake.yml": GH_CLI,
        "branch-sync.yml": GH_CLI,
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
        token_env="GH_TOKEN",
    )

    FORGEJO: ClassVar[WorkflowDialect] = WorkflowDialect(
        forge=ForgeKind.FORGEJO.value,
        directory=".forgejo/workflows",
        server_url="${{ github.server_url }}",
        dependabot=False,
        token_env="",
        ported=FORGEJO_PORTED,
        waived=FORGEJO_WAIVED,
    )

    def select(self, cfg: GhConfig) -> WorkflowDialect:
        """Forgejo only when `.vibey-gh.toml` declares it. An undeclared repository keeps the
        GitHub files it has, as every command that predates `[platform]` does; GitLab and
        Bitbucket have no dialect yet, so they keep them too.

        On Forgejo, a template that calls the forge is waived until `[platform] token_env`
        names the variable its token is read from: without it the call has no credential."""
        if not (cfg.platform.declared and cfg.platform.kind == self.FORGEJO.forge):
            return self.GITHUB
        if cfg.platform.token_env:
            return replace(self.FORGEJO, token_env=cfg.platform.token_env)
        return replace(
            self.FORGEJO,
            ported=self.FORGEJO_PORTED - self.FORGEJO_NEEDS_TOKEN,
            waived={
                **self.FORGEJO_WAIVED,
                **dict.fromkeys(self.FORGEJO_NEEDS_TOKEN, self.NO_TOKEN_ENV),
            },
        )

    def others(self, dialect: WorkflowDialect) -> Sequence[WorkflowDialect]:
        return tuple(d for d in (self.GITHUB, self.FORGEJO) if d.directory != dialect.directory)

    def installs(self, dialect: WorkflowDialect, template: str) -> bool:
        return dialect.ported is None or template in dialect.ported

    def waiver(self, dialect: WorkflowDialect, template: str) -> str:
        return (dialect.waived or {}).get(template, "has not been ported yet")
