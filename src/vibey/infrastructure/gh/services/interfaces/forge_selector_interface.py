# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam that turns `[platform]` into a forge adapter (vibey ADR-0016; #138).

It is the only code that reads `[platform] kind`, and so the only code that knows which
adapters exist. Everything else asks it for "this repository's forge" and gets a
`ForgeAdapterInterface` back, never a class named after a platform.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.forge_kind import ForgeKind
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
        ForgeAdapterInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.forge_reader_interface import (
        ForgeReaderInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.gh_retry_interface import GhRetryInterface
    from vibey.infrastructure.gh.services.interfaces.git_hub_pipeline_steps_interface import (
        GitHubPipelineStepsInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.git_hub_pipelines_interface import (
        GitHubPipelinesInterface,
    )


@runtime_checkable
class ForgeSelectorInterface(Protocol):
    """Picks the adapter for the forge a repository's configuration names."""

    @property
    def kinds(self) -> frozenset[ForgeKind]:
        """Every kind this selector can build an adapter for, and no other."""
        ...

    def select(self, cfg: GhConfig) -> ForgeAdapterInterface:
        """The adapter for `cfg.platform`, bound to the repository at `cfg.root`.

        Builds it and asks the forge nothing. Raises `ValueError` saying the adapter is not
        implemented yet when `cfg.platform.kind` names a forge this selector has no adapter
        for, rather than handing back one that would drive the wrong forge.
        """
        ...

    def current(self) -> ForgeAdapterInterface:
        """The adapter for the configuration `load_config()` finds from the working
        directory. Builds it and asks the forge nothing, like `select`."""
        ...

    def resolve(
        self, forge: ForgeAdapterInterface | None, cfg: GhConfig | None = ...
    ) -> ForgeAdapterInterface:
        """`forge` when a caller injected one, else `select(cfg)` when `cfg` is given, else
        `current()`. Every function that reaches the forge starts with this call."""
        ...

    def automation(
        self, cfg: GhConfig | None = ..., *, retry: GhRetryInterface | None = ...
    ) -> ForgeAdapterInterface:
        """The adapter for a command that drove GitHub before there was a platform table:
        GitHub unless `.vibey-gh.toml` declares a forge. `retry` is given to the GitHub
        transport."""
        ...

    def pipelines(
        self, cfg: GhConfig | None = ..., *, repository: str | None = ...
    ) -> GitHubPipelinesInterface:
        """GitHub's workflow runs for this repository (`repository` overrides which; "" lets
        `gh` find it from the clone). `ValueError` when a forge other than GitHub is
        declared."""
        ...

    def pipeline_steps(
        self,
        cfg: GhConfig | None = ...,
        *,
        repository: str = ...,
        retry: GhRetryInterface | None = ...,
    ) -> GitHubPipelineStepsInterface:
        """The GitHub verbs a workflow step needs beyond the neutral ones, for `repository`
        (else this one). `ValueError` when a forge other than GitHub is declared."""
        ...

    def snapshot_reader(
        self, cfg: GhConfig, *, forge: str, repository: str, per_page: int
    ) -> ForgeReaderInterface:
        """The reader `forge-snapshot` walks for `forge`, bound to `repository`."""
        ...

    def repository_for(self, cfg: GhConfig, forge: str) -> tuple[str, str]:
        """The repository `forge-snapshot` reads when none is named, and a problem."""
        ...
