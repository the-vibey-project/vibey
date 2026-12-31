# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Action` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.fallback_pin import FallbackPin
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
        ForgeAdapterInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.review_contract_interface import (
        ReviewContractInterface,
    )


@runtime_checkable
class ActionInterface(Protocol):
    @staticmethod
    def render_hook(source: Path, cfg: GhConfig) -> str:
        """A git hook template with this repository's values substituted in."""
        ...

    @staticmethod
    def rerender_version_pinned(
        cfg: GhConfig, *, fallback_pin: FallbackPin | None = ...
    ) -> list[str]:
        """Rewrite every managed workflow whose rendered text the version just changed."""
        ...

    @staticmethod
    def with_sovereign_fallback(workflow: str) -> str:
        """`workflow` with a second local lane that runs after the paid review."""
        ...

    @staticmethod
    def render_workflow(
        source: Path,
        cfg: GhConfig,
        *,
        fallback_pin: FallbackPin | None = ...,
        contract: ReviewContractInterface | None = ...,
    ) -> str:
        """`source` with this repository's values substituted in."""
        ...

    @staticmethod
    def forge_notices(cfg: GhConfig) -> list[str]:
        """What the forge's dialect leaves out, and files left in another forge's directory."""
        ...

    @staticmethod
    def installation_notices(*, forge: ForgeAdapterInterface | None = ...) -> tuple[str, ...]:
        """Best-effort secret inventory plus settings the GitHub API cannot infer safely."""
        ...

    @staticmethod
    def union_merge_lines(cfg: GhConfig) -> list[str]: ...

    @staticmethod
    def missing_union_merge_lines(cfg: GhConfig) -> list[str]:
        """Which `merge=union` declarations `.gitattributes` does not already carry."""
        ...

    @staticmethod
    def apply_union_merge(cfg: GhConfig) -> str | None:
        """Append the missing declarations, never rewriting what is already there."""
        ...

    @staticmethod
    def install(
        cfg: GhConfig | None = ...,
        hooks_path: bool = ...,
        *,
        fallback_pin: FallbackPin | None = ...,
        hooks_only: bool = ...,
    ) -> Sequence[ActionInterface]: ...

    @staticmethod
    def installed(
        cfg: GhConfig | None = ...,
        local: bool = ...,
        *,
        fallback_pin: FallbackPin | None = ...,
        frameworks: bool = ...,
    ) -> tuple[bool, list[str]]:
        """Whether the hooks are present, current, and — when `local` — actually wired up."""
        ...
