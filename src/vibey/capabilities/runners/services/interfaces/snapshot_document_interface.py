# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam of a run's capability document (SP-LOOPS Phase 4, Task 2; R1)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from vibey.capabilities.runners.models.capability_snapshot import CapabilitySnapshot
    from vibey.capabilities.runners.models.mcp_server_spec import McpServerSpec
    from vibey.capabilities.runners.services.interfaces.bundle_spec_interface import (
        BundleSpecInterface,
    )


@runtime_checkable
class SnapshotDocumentInterface(Protocol):
    """What one run is given, as the conductor hands it to a runner that never imports vibey:
    the snapshot's digest, plugin copies, qualified skill names and MCP servers, the person's
    web, instruction-file, size and capability token budget settings, and the run's input
    folders."""

    version: int

    digest: str

    plugin_dirs: tuple[Path, ...]

    skills: tuple[str, ...]

    mcp_servers: tuple[McpServerSpec, ...]

    builtin_web: bool

    instruction_files: tuple[str, ...]

    instruction_max_bytes: int

    capability_prompt_tokens: int

    capability_answer_tokens: int

    folders: tuple[Path, ...]

    @classmethod
    def of(
        cls, snapshot: CapabilitySnapshot, bundle: BundleSpecInterface, folders: Sequence[Path]
    ) -> Self:
        """The document of `snapshot`, resolved from `bundle`, for a run given `folders`."""
        ...

    def to_json(self) -> str:
        """Canonical JSON: sorted keys, ASCII only, the same text for the same document. MCP
        servers are written in the `[[loops.mcp_servers]]` table shape, names only: an
        environment value is never written."""
        ...

    @classmethod
    def from_json(cls, text: str, folder: Path) -> Self:
        """The document `text` holds, read strictly, for the document that lives in `folder`.
        Raises `SnapshotDocumentError` for anything the writer would not have written: an
        unknown or missing key, a version other than 2 (checked before any missing key), a digest that is not a sha256, a plugin
        folder outside `folder` (through a symlink too) or without its
        `.claude-plugin/plugin.json`, an input folder that is not absolute, a skill not named
        `plugin:skill`, or a server or setting the `[loops]` rule refuses (a secret-named
        `env_allow` included)."""
        ...
