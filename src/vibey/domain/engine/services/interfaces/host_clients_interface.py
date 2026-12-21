# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for planning and rendering host-LLM MCP client configurations (ADR-0100).

The domain types the seam is declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.connect_plan_item import ConnectPlanItem
    from vibey.domain.engine.services.interfaces.host_clients_interface import HostClientsInterface


@runtime_checkable
class HostClientsInterface(Protocol):
    def all(self) -> tuple[Any, ...]:
        """Every supported frontier LLM host client."""
        ...

    def by_id(self, client_id: str) -> Any | None:
        """Look up a client specification by its identifier, or None."""
        ...

    def resolve_launch(
        self,
        *,
        which_vibey: str | None,
        python_executable: str,
        protocol: HostClientsInterface = ...,
    ) -> Any:
        """Resolve the command and args a client should launch: `vibey mcp` (an MCP server) or
        `vibey acp` (an ACP agent), or the Python fallback running the same."""
        ...

    def carries(self, spec: Any, launch: Any, existing_content: str | None) -> bool:
        """Whether a config's text already holds a `vibey` entry running `launch` (its command,
        leading `args` and required `type`; the person's other keys and extra flags are theirs),
        however it is laid out; a JSON file with comments or trailing commas is read leniently,
        and one that cannot be parsed at all does not carry it. Only reads."""
        ...

    def names_vibey(self, spec: Any, existing_content: str | None) -> bool:
        """Whether the file holds any `vibey` entry at all, whatever it runs. Only reads."""
        ...

    def snippet(self, spec: Any, launch: Any) -> str:
        """The `"<root key>": {"vibey": {...}}` text to paste into a JSON client's top-level
        object by hand, exactly the entry `plan_one` would merge."""
        ...

    def plan_one(
        self,
        spec: Any,
        *,
        home_dir: str,
        project_dir: str,
        platform: str,
        launch: Any,
        existing_content: str | None,
        homes: Any = ...,
    ) -> ConnectPlanItem:
        """Compute the idempotent merge plan for one host client: `unchanged` (never
        reformatted) when the file already carries a `vibey` entry running `launch`; otherwise
        only the entry's `type`, `command` and leading `args` change, the person's other keys
        and extra flags kept. A file that cannot be parsed -- not strict JSON, invalid TOML,
        nested too deeply -- raises `HostClientError`, never anything else."""
        ...

    def resolve_clients(self, requested: Sequence[str] | None) -> tuple[Any, ...]:
        """Resolve a list of client ids (or None/empty for all) into specifications."""
        ...
