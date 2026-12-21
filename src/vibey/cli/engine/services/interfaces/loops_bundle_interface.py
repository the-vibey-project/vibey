# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LoopsBundle` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.loops_bundle_commands_interface import (
        LoopsBundleCommandsInterface,
    )


@runtime_checkable
class LoopsBundleInterface(Protocol):
    @classmethod
    def loops_bundle(cls) -> LoopsBundleCommandsInterface: ...

    @staticmethod
    def marketplace_add_cmd(name: str, source: str, ref: str | None = ...) -> None:
        """Declare a marketplace in your own vibey.toml; nothing is fetched until `update`."""
        ...

    @staticmethod
    def marketplace_update_cmd(name: str | None = ...) -> None:
        """Fetch, check and lock a marketplace: the only command that reaches the network."""
        ...

    @staticmethod
    def marketplace_list_cmd(as_json: Any = ...) -> None:
        """Each marketplace and what the lock holds of it; fetches and hashes nothing."""
        ...

    @staticmethod
    def plugin_add_cmd(spec: str) -> None:
        """Give every loop a plugin from a declared marketplace."""
        ...

    @staticmethod
    def plugin_remove_cmd(name: str) -> None:
        """Stop giving every loop a plugin (the research default included)."""
        ...

    @staticmethod
    def mcp_add_cmd(
        name: str,
        command: list[str] | None = ...,
        local: bool = ...,
        remote: str | None = ...,
        env_allow: list[str] | None = ...,
    ) -> None:
        """Give every loop an MCP server: --local -- CMD ARG... or --remote URL."""
        ...

    @staticmethod
    def mcp_list_cmd(as_json: Any = ...) -> None:
        """The MCP servers in your own vibey.toml."""
        ...

    @staticmethod
    def skills_list_cmd(as_json: Any = ...) -> None:
        """The skills a run would get, resolved from the lock with no network."""
        ...

    @staticmethod
    def snapshots_prune_cmd(older_than_days: int = ...) -> None:
        """Remove finished runs' snapshots past an age, under your own store only."""
        ...
