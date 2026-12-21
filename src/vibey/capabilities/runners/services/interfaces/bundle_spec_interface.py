# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam of the loop capability bundle (SP-LOOPS Task 3)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from vibey.capabilities.runners.models.marketplace_spec import MarketplaceSpec
    from vibey.capabilities.runners.models.mcp_server_spec import McpServerSpec
    from vibey.capabilities.runners.models.plugin_spec import PluginSpec


@runtime_checkable
class BundleSpecInterface(Protocol):
    """What every loop may be given: marketplaces, plugins, MCP servers and skills by name, the
    names the person or a project has switched off, and the person's own settings for the
    engine's web tools, instruction files, snapshot sweep and capability token budgets."""

    marketplaces: tuple[MarketplaceSpec, ...]

    plugins: tuple[PluginSpec, ...]

    mcp_servers: tuple[McpServerSpec, ...]

    skills: tuple[str, ...]

    disabled: frozenset[str]

    builtin_web: bool

    instruction_files: tuple[str, ...]

    instruction_max_bytes: int

    snapshot_max_age_days: int

    capability_prompt_tokens: int

    capability_answer_tokens: int

    @classmethod
    def disable_names(cls, raw: object) -> tuple[str, ...]:
        """A `disable` list, from the person's file or a project's, held to the same rule: at
        most 256 plain names, each once. Raises `BundleError` at `loops.disable`."""
        ...

    @classmethod
    def option_safe_text(cls, value: object, path: str) -> str:
        """A source or ref anywhere (the bundle, the lock): non-empty, bounded, free of control
        characters and never starting with `-`. Raises `BundleError` at `path`."""
        ...

    def narrowed_by(self, disabled: Iterable[str]) -> Self:
        """This bundle without the plugins, MCP servers and skills named in `disabled`, with
        those names added to `disabled` (so a skill inside a kept plugin is dropped later too).
        Marketplaces are never removed: narrowing takes capabilities away, it adds none."""
        ...
